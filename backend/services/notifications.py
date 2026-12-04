"""Notifications service.

Notifications are stored in the database first (so nothing is lost while the
bot or a background worker is busy) and *delivered* later by the bot layer via
:func:`mark_sent`. This keeps the service layer free of any aiogram import.
"""
from __future__ import annotations

from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.utils import utcnow
from database.models import Notification, NotificationChannel, NotificationType

MAX_TITLE = 255


async def create(
    session: AsyncSession,
    *,
    type: NotificationType,
    title: str,
    body: str = "",
    user_id: Optional[int] = None,
    admin_id: Optional[int] = None,
    ticket_id: Optional[int] = None,
    channel: NotificationChannel = NotificationChannel.TELEGRAM,
) -> Notification:
    notification = Notification(
        type=type,
        channel=channel,
        title=(title or "")[:MAX_TITLE],
        body=body or "",
        user_id=user_id,
        admin_id=admin_id,
        ticket_id=ticket_id,
    )
    session.add(notification)
    await session.flush()
    return notification


async def notify_customer(
    session: AsyncSession,
    *,
    type: NotificationType,
    title: str,
    body: str = "",
    user_id: int,
    ticket_id: Optional[int] = None,
) -> Notification:
    return await create(
        session, type=type, title=title, body=body, user_id=user_id, ticket_id=ticket_id
    )


async def notify_admin(
    session: AsyncSession,
    *,
    type: NotificationType,
    title: str,
    body: str = "",
    admin_id: Optional[int] = None,
    ticket_id: Optional[int] = None,
) -> Notification:
    return await create(
        session, type=type, title=title, body=body, admin_id=admin_id, ticket_id=ticket_id
    )


async def pending(
    session: AsyncSession,
    *,
    channel: NotificationChannel = NotificationChannel.TELEGRAM,
    limit: int = 50,
) -> Sequence[Notification]:
    statement = (
        select(Notification)
        .where(Notification.is_sent.is_(False))
        .where(Notification.channel == channel)
        .order_by(Notification.created_at.asc())
        .limit(limit)
    )
    return (await session.scalars(statement)).all()


async def mark_sent(
    session: AsyncSession, notification: Notification, *, error: Optional[str] = None
) -> Notification:
    notification.is_sent = error is None
    notification.sent_at = utcnow() if error is None else None
    notification.error = error
    await session.flush()
    return notification


async def for_user(session: AsyncSession, user_id: int, *, limit: int = 20) -> Sequence[Notification]:
    statement = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    return (await session.scalars(statement)).all()
