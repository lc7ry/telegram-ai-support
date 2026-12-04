"""Background maintenance jobs for the bot process.

* **SLA breaches** — active tickets whose first-response deadline passed get a
  dashboard record plus one alert to the support group.
* **Customer follow-ups** — tickets left "waiting for customer" for a while get
  a single gentle nudge, then never again.

Both jobs are idempotent: they check the ``notifications`` table before writing,
so restarting the bot never re-notifies the same ticket.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services import notifications as notifications_service
from backend.services import tickets as tickets_service
from backend.services.utils import utcnow
from bot import services as bot_services
from bot.i18n import normalize_lang, t
from database.models import (
    Notification,
    NotificationChannel,
    NotificationType,
    Ticket,
    TicketStatus,
    User,
)
from database.session import session_scope

logger = logging.getLogger(__name__)

SLA_INTERVAL_SECONDS = 300
FOLLOWUP_INTERVAL_SECONDS = 900
FOLLOWUP_AFTER_MINUTES = 24 * 60


async def _has_notification(
    session: AsyncSession, ticket_id: int, type_: NotificationType
) -> bool:
    found = await session.scalar(
        select(Notification.id)
        .where(Notification.ticket_id == ticket_id)
        .where(Notification.type == type_)
        .limit(1)
    )
    return found is not None


async def run_sla_check(bot: Bot) -> int:
    """Record SLA breaches and alert the support group once per ticket."""
    breached: list[str] = []
    async with session_scope() as session:
        for ticket in await tickets_service.overdue_tickets(session, limit=25):
            if await _has_notification(session, ticket.id, NotificationType.SLA_BREACH):
                continue
            await notifications_service.create(
                session,
                type=NotificationType.SLA_BREACH,
                title=f"SLA breach: {ticket.public_ref}",
                body=ticket.subject,
                ticket_id=ticket.id,
                channel=NotificationChannel.DASHBOARD,
            )
            breached.append(ticket.public_ref)

    if breached:
        await bot_services.alert_group(
            bot,
            "⏰ SLA breached (first response overdue):\n" + "\n".join(f"• {ref}" for ref in breached),
        )
    return len(breached)


async def run_followup_check(bot: Bot) -> int:
    """Nudge customers whose ticket has been waiting on them for a while."""
    cutoff = utcnow() - timedelta(minutes=FOLLOWUP_AFTER_MINUTES)
    nudged = 0
    async with session_scope() as session:
        rows = (
            await session.scalars(
                select(Ticket)
                .where(Ticket.status == TicketStatus.WAITING_CUSTOMER.value)
                .where(Ticket.last_agent_message_at.is_not(None))
                .where(Ticket.last_agent_message_at < cutoff)
                .order_by(Ticket.last_agent_message_at.asc())
                .limit(25)
            )
        ).all()
        for ticket in rows:
            if await _has_notification(session, ticket.id, NotificationType.FOLLOW_UP):
                continue
            user = await session.get(User, ticket.user_id)
            if user is None or user.is_blocked_bot or user.is_banned:
                continue
            lang = normalize_lang(user.language)
            await notifications_service.notify_customer(
                session,
                type=NotificationType.FOLLOW_UP,
                title=f"Follow-up {ticket.public_ref}",
                body=t("followup_nudge", lang, ref=ticket.public_ref),
                user_id=user.id,
                ticket_id=ticket.id,
            )
            nudged += 1
    return nudged


async def maintenance_loop(bot: Bot) -> None:
    """Periodically run the SLA and follow-up jobs until cancelled."""
    tick = 30
    sla_timer = 0
    followup_timer = FOLLOWUP_INTERVAL_SECONDS  # run once shortly after start
    while True:
        try:
            await asyncio.sleep(tick)
            sla_timer += tick
            followup_timer += tick
            if sla_timer >= SLA_INTERVAL_SECONDS:
                sla_timer = 0
                await run_sla_check(bot)
            if followup_timer >= FOLLOWUP_INTERVAL_SECONDS:
                followup_timer = 0
                await run_followup_check(bot)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - a job failure must not kill the loop
            logger.exception("maintenance job failed")


__all__ = ["run_sla_check", "run_followup_check", "maintenance_loop"]
