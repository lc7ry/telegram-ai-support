"""FastAPI application factory: REST API, dashboard pages and WebSocket.

Run with::

    uvicorn backend.main:app --host 0.0.0.0 --port 8000

or, from the project root, ``python run.py api``.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.routers import api, auth, pages, ws
from config.logging_setup import configure_logging
from config.settings import settings
from database.create_tables import init_database
from database.session import dispose_engine, engine

configure_logging()
logger = logging.getLogger("support.api")

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Idempotent: makes a fresh deploy boot without a manual init step.
    try:
        await init_database(create=True)
    except Exception as exc:  # noqa: BLE001 - never block startup on db hiccups
        logger.warning("database initialisation skipped: %s", exc)
    logger.info("%s API ready (env=%s)", settings.app_name, settings.app_env)
    try:
        yield
    finally:
        await dispose_engine()


def create_app() -> FastAPI:
    app = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> dict[str, str]:
        """Health check for hosting platforms; also verifies database connectivity."""
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - health checks should return 503
            logger.warning("health check database probe failed: %s", exc)
            raise HTTPException(status_code=503, detail="database unavailable") from exc
        return {"status": "ok"}

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    app.include_router(auth.router)
    app.include_router(pages.router)
    app.include_router(api.router)
    app.include_router(ws.router)
    return app


app = create_app()


__all__ = ["app", "create_app"]
