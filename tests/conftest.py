"""Pytest configuration shared by the whole suite.

The environment is configured **before** any project module is imported so the
cached ``settings`` object (and therefore the database engine) points at a
throw-away SQLite file instead of the developer's real ``support.db``.
"""
from __future__ import annotations

import asyncio
import os
import tempfile
from pathlib import Path

import pytest

_DB_PATH = Path(tempfile.gettempdir()) / "support_system_test.db"
for _suffix in ("", "-wal", "-shm"):
    _file = Path(f"{_DB_PATH}{_suffix}")
    if _file.exists():
        _file.unlink()

os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_DB_PATH.as_posix()}"
os.environ["SYNC_DATABASE_URL"] = ""
os.environ["APP_ENV"] = "testing"
os.environ["DEBUG"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["BOT_TOKEN"] = "123456:TEST-TOKEN"
os.environ["SUPPORT_GROUP_ID"] = "0"
os.environ["ADMIN_IDS"] = ""
os.environ["AGENT_IDS"] = ""
os.environ["AI_PROVIDER"] = "none"
os.environ["BOOTSTRAP_ADMIN_USERNAME"] = "admin"
os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "admin@example.com"
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "ChangeMe123!"


@pytest.fixture(scope="session", autouse=True)
def _prepare_database():
    """Create the schema (and seed defaults) once, before any test runs."""
    from database.create_tables import init_database
    from database.session import dispose_engine

    async def _setup() -> None:
        try:
            await init_database(create=True)
        finally:
            await dispose_engine()

    asyncio.run(_setup())
    yield


@pytest.fixture(scope="session")
def arun():
    """Run an async coroutine in a fresh event loop with a ready test database.

    A fresh loop per call (plus an engine dispose in ``finally``) keeps
    aiosqlite connections from leaking across loops, so the suite stays
    deterministic without extra plugins.
    """

    def _run(coro):
        async def _wrapper():
            from database.create_tables import init_database
            from database.session import dispose_engine

            try:
                await init_database(create=True)
                return await coro
            finally:
                await dispose_engine()

        return asyncio.run(_wrapper())

    return _run
