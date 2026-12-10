"""Central application settings.

All values are loaded from environment variables (and a local ``.env`` file).
Nothing is hard-coded: this is the single place where secrets enter the app.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _split_csv(value: Any) -> List[str]:
    """Accept ``"1,2,3"`` / ``"[1,2,3]"`` / ``1`` and return a list of str."""
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


def to_async_database_url(value: Any) -> str:
    """Force any DB URL onto the app's *async* driver.

    Hosting panels hand out URLs like ``mysql://…``, ``mariadb://…`` or
    ``postgres://…`` which imply a *synchronous* driver (``MySQLdb``/``psycopg2``);
    the app runs on an async engine, so the backend is rewritten to
    ``mysql+aiomysql`` / ``postgresql+asyncpg`` / ``sqlite+aiosqlite``. This is
    done by backend name (not a fixed prefix list) and case-insensitively, so
    every MySQL variant — ``mysql://``, ``mariadb://``, ``mysql+pymysql://``,
    ``mysql+mysqldb://`` … — maps to ``mysql+aiomysql`` and never reaches the
    missing ``MySQLdb`` driver. MySQL also gets ``charset=utf8mb4`` so Telegram
    emoji are stored correctly.
    """
    url = "" if value is None else str(value).strip()
    if not url or "://" not in url:
        return url

    scheme, _, rest = url.partition("://")
    backend = scheme.split("+", 1)[0].lower()
    if backend in {"mysql", "mariadb"}:
        new_scheme = "mysql+aiomysql"
    elif backend in {"postgres", "postgresql"}:
        new_scheme = "postgresql+asyncpg"
    elif backend == "sqlite":
        new_scheme = "sqlite+aiosqlite"
    else:
        return url

    url = f"{new_scheme}://{rest}"
    if new_scheme == "mysql+aiomysql" and "charset=" not in url:
        url += ("&" if "?" in url else "?") + "charset=utf8mb4"
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---------------------------------------------------------
    app_name: str = "Support System"
    app_env: str = "development"          # development | production
    debug: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    # --- Database ------------------------------------------------------------
    database_url: str = "sqlite+aiosqlite:///./support.db"
    sync_database_url: str = ""

    @property
    def alembic_url(self) -> str:
        """Synchronous URL for Alembic (derived if not provided)."""
        if self.sync_database_url:
            return self.sync_database_url
        url = self.database_url
        return (
            url.replace("+aiosqlite", "")
            .replace("+aiomysql", "+pymysql")
            .replace("+asyncpg", "+psycopg2")
            .replace("postgresql+psycopg2", "postgresql")
        )

    # --- Telegram ------------------------------------------------------------
    bot_token: str = ""
    support_group_id: int = 0  # Audit log / general support group
    urgent_group_id: int = 0  # Dedicated urgent-ticket group
    account_deposit_group_id: int = 0  # New Account and Deposit requests group
    new_account_topic_id: int = 17  # Forum topic for new-account requests
    deposit_topic_id: int = 18  # Forum topic for deposit requests
    # ``Optional`` list fields keep the CSV before-validator in charge: pydantic
    # only skips its JSON pre-decoding for union-typed complex fields, so
    # ``ADMIN_IDS=1,2`` and ``ADMIN_IDS=`` both work (and ``[1,2]`` still does).
    admin_ids: Optional[List[int]] = Field(default_factory=list)
    agent_ids: Optional[List[int]] = Field(default_factory=list)

    # --- Web / sessions ------------------------------------------------------
    secret_key: str = "change-me"
    session_cookie: str = "ss_session"
    session_max_age: int = 60 * 60 * 12
    cookie_secure: bool = False

    # --- Bootstrap admin -----------------------------------------------------
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_email: str = "admin@example.com"
    bootstrap_admin_password: str = "ChangeMe123!"

    # --- AI ------------------------------------------------------------------
    ai_provider: str = "none"             # openai | openrouter | ollama | azure | none
    ai_api_key: str = ""
    ai_base_url: str = ""
    ai_model: str = "gpt-4o-mini"
    ai_embedding_model: str = "text-embedding-3-small"
    ai_timeout: int = 30
    ai_max_tokens: int = 700
    ai_temperature: float = 0.2
    ai_confidence_threshold: float = 0.55

    @property
    def ai_enabled(self) -> bool:
        return self.ai_provider.lower() not in {"", "none", "off", "disabled"}

    # --- Support hours -------------------------------------------------------
    support_hours_start: int = 9
    support_hours_end: int = 18
    support_timezone: str = "Asia/Baghdad"
    support_days: Optional[List[int]] = Field(default_factory=lambda: [0, 1, 2, 3, 4])

    # --- Rate limiting -------------------------------------------------------
    rate_limit_window: int = 10
    rate_limit_max_messages: int = 6
    flood_limit_messages: int = 20
    flood_limit_window: int = 60

    # --- SLA -----------------------------------------------------------------
    sla_first_response_minutes: int = 30
    sla_urgent_minutes: int = 10

    # --- Logging -------------------------------------------------------------
    log_level: str = "INFO"
    log_dir: str = "logs"

    # ------------------------------------------------------------------ validators
    @field_validator("admin_ids", "agent_ids", "support_days", mode="before")
    @classmethod
    def _parse_int_lists(cls, value: Any) -> List[int]:
        parts = _split_csv(value)
        return [int(p) for p in parts]

    @field_validator("database_url", mode="before")
    @classmethod
    def _force_async_driver(cls, value: Any) -> str:
        return to_async_database_url(value)

    @field_validator("sync_database_url", "ai_base_url", "ai_api_key", "bot_token", mode="before")
    @classmethod
    def _blank_to_str(cls, value: Any) -> str:
        return "" if value is None else str(value)

    # ------------------------------------------------------------------ helpers
    def is_admin(self, telegram_id: int) -> bool:
        return telegram_id in set(self.admin_ids)

    def is_agent(self, telegram_id: int) -> bool:
        return telegram_id in set(self.agent_ids) or self.is_admin(telegram_id)


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance (import-safe, env read once)."""
    return Settings()


settings = get_settings()
