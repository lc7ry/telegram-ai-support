"""aiogram middlewares: DB session, user upsert, anti-spam and support hours."""
from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from backend.services import settings_service, users as users_service
from backend.services.ratelimit import check_incoming
from bot.i18n import DEFAULT_LANGUAGE, normalize_lang, t
from config.settings import settings
from database.session import session_scope

Handler = Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]]


class DbSessionMiddleware(BaseMiddleware):
    """Open one transaction per update and expose it as ``data['session']``."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: Dict[str, Any]) -> Any:
        async with session_scope() as session:
            data["session"] = session
            return await handler(event, data)


def _tg_user(event: TelegramObject):
    return getattr(event, "from_user", None)


class UserMiddleware(BaseMiddleware):
    """Upsert the customer row and make it available as ``data['user']``."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: Dict[str, Any]) -> Any:
        session = data.get("session")
        tg = _tg_user(event)
        if session is None or tg is None:
            return await handler(event, data)

        user, created = await users_service.get_or_create_user(
            session,
            tg.id,
            username=tg.username,
            first_name=tg.first_name,
            last_name=tg.last_name,
            language=DEFAULT_LANGUAGE,
        )
        # Preserve the language explicitly selected by the customer.
        # English ("en") is valid and must never be reset to Sorani.
        # New users still receive the configured default language (Sorani).
        user.language = normalize_lang(user.language or DEFAULT_LANGUAGE)

        data["user"] = user
        data["lang"] = user.language

        if user.is_banned and not settings.is_agent(tg.id):
            if isinstance(event, Message):
                try:
                    await event.answer(t("banned_user", user.language))
                except Exception:  # noqa: BLE001
                    pass
            return None

        return await handler(event, data)


class AntiSpamMiddleware(BaseMiddleware):
    """Rate-limit, flood-control and repeat detection for non-staff senders."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: Dict[str, Any]) -> Any:
        tg = _tg_user(event)
        user = data.get("user")
        if isinstance(event, CallbackQuery) and user and user.is_banned:
            return None
        if isinstance(event, CallbackQuery):
            # Button presses are cheap; don't spend the customer's rate budget.
            return await handler(event, data)
        if tg is None or settings.is_agent(tg.id):
            return await handler(event, data)

        text = ""
        if isinstance(event, Message):
            text = event.text or event.caption or ""

        result = await check_incoming(tg.id, text)
        if not result:
            lang = data.get("lang", DEFAULT_LANGUAGE)
            try:
                if result.reason == "rate_limited":
                    await event.answer(t("rate_limited", lang, seconds=max(1, result.retry_after)))
                else:
                    await event.answer(t("flood_muted", lang))
            except Exception:  # noqa: BLE001 - never break the update
                pass
            return None
        return await handler(event, data)


class SupportHoursMiddleware(BaseMiddleware):
    """Expose ``data['within_hours']`` so handlers can advise on closures."""

    async def __call__(self, handler: Handler, event: TelegramObject, data: Dict[str, Any]) -> Any:
        session = data.get("session")
        if session is not None:
            try:
                data["within_hours"] = await settings_service.is_within_support_hours(session)
            except Exception:  # noqa: BLE001
                data["within_hours"] = True
        else:
            data["within_hours"] = True
        return await handler(event, data)


__all__ = [
    "DbSessionMiddleware",
    "UserMiddleware",
    "AntiSpamMiddleware",
    "SupportHoursMiddleware",
]
