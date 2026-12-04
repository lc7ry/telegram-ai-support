"""Async database engine, session factory and helpers."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from config.settings import settings, to_async_database_url

# Safety net: make the legacy sync driver name ``MySQLdb`` always resolvable so a
# raw ``mysql://`` URL can never raise ``ModuleNotFoundError``. The URL is forced
# onto the async driver below, so this normally stays unused.
try:  # pragma: no cover - depends on installed drivers
    import pymysql  # noqa: F401  (ships with aiomysql)

    pymysql.install_as_MySQLdb()
except Exception:  # pragma: no cover
    pass

# Normalise at the point of use as well as in the settings validator, so no
# mysql:// / mariadb:// / postgres:// URL can reach a synchronous driver.
_database_url = to_async_database_url(settings.database_url)

_is_sqlite = _database_url.startswith("sqlite")

_engine_kwargs: dict = {"echo": False, "future": True, "pool_pre_ping": True}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine: AsyncEngine = create_async_engine(_database_url, **_engine_kwargs)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


if _is_sqlite:

    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover - driver hook
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields a session and always closes it."""
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    """Transactional scope for scripts, bot handlers and background jobs."""
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def dispose_engine() -> None:
    await engine.dispose()
