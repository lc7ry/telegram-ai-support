"""aiogram 3 bootstrap: middlewares, routers, polling and background jobs.

Entry point used by ``python run.py bot`` and ``python run.py all``.
"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.backoff import BackoffConfig

from backend.services import settings_service
from bot import services as bot_services
from bot.handlers import all_routers
from bot.jobs import maintenance_loop
from bot.middlewares import (
    AntiSpamMiddleware,
    DbSessionMiddleware,
    SupportHoursMiddleware,
    UserMiddleware,
)
from config.logging_setup import configure_logging
from config.settings import settings
from database.session import dispose_engine, engine, session_scope
from database.models import TicketTelegramThread

logger = logging.getLogger(__name__)

NOTIFY_INTERVAL_SECONDS = 15
# Telegram occasionally returns 502s or resets connections. Use a slower,
# capped retry schedule so transient outages do not hammer getUpdates.
POLLING_BACKOFF = BackoffConfig(
    min_delay=5.0,
    max_delay=60.0,
    factor=2.0,
    jitter=0.2,
)
POLLING_TIMEOUT_SECONDS = 30


def build_dispatcher() -> Dispatcher:
    """Wire middlewares and routers in the correct order."""
    dispatcher = Dispatcher(storage=MemoryStorage())

    for observer in (dispatcher.message, dispatcher.callback_query):
        observer.outer_middleware(DbSessionMiddleware())
        observer.outer_middleware(UserMiddleware())
        observer.outer_middleware(AntiSpamMiddleware())
        observer.outer_middleware(SupportHoursMiddleware())

    for router in all_routers():
        dispatcher.include_router(router)

    return dispatcher


async def notification_loop(bot: Bot) -> None:
    """Continuously deliver queued Telegram notifications to customers."""
    while True:
        try:
            sent = await bot_services.deliver_notifications(bot, limit=100)
            if sent:
                logger.info("delivered %s queued notification(s)", sent)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - keep the loop alive
            logger.exception("notification delivery failed")
        await asyncio.sleep(NOTIFY_INTERVAL_SECONDS)


async def _warm_settings() -> None:
    """Touch the support-hours config once so a bad timezone is logged early."""
    try:
        async with session_scope() as session:
            await settings_service.support_hours_config(session)
    except Exception:  # noqa: BLE001 - non-fatal
        logger.warning("could not read support-hours config at startup", exc_info=True)


async def run_bot() -> None:
    """Start long polling and the background workers until cancelled."""
    configure_logging()
    if not settings.bot_token:
        raise RuntimeError(
            "BOT_TOKEN is not set. Add it to your .env file before starting the bot."
        )

    # Create the topic mapping table safely on existing deployments.
    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: TicketTelegramThread.__table__.create(sync_conn, checkfirst=True))

    await _warm_settings()

    bot = Bot(settings.bot_token)
    dispatcher = build_dispatcher()

    notify_task = asyncio.create_task(notification_loop(bot), name="notify-loop")
    maintenance_task = asyncio.create_task(maintenance_loop(bot), name="maintenance-loop")

    try:
        # Long polling requires the webhook to be disabled. Preserve queued
        # updates on restart so a temporary host/network outage does not drop
        # customer messages.
        await bot.delete_webhook(drop_pending_updates=False)
        logger.info(
            "Bot is running (long polling; timeout=%ss, retry=%ss..%ss).",
            POLLING_TIMEOUT_SECONDS,
            POLLING_BACKOFF.min_delay,
            POLLING_BACKOFF.max_delay,
        )
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
            polling_timeout=POLLING_TIMEOUT_SECONDS,
            backoff_config=POLLING_BACKOFF,
        )
    finally:
        for task in (notify_task, maintenance_task):
            task.cancel()
        await asyncio.gather(notify_task, maintenance_task, return_exceptions=True)
        await bot.session.close()
        await dispose_engine()


__all__ = ["run_bot", "build_dispatcher"]
