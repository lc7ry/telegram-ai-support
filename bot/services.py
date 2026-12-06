"""Bot-side helpers: staff checks, ticket intake, staff alerts and delivery.

This module is the bridge between aiogram and the shared service layer. It never
commits — the caller's ``session_scope`` (opened by the DB middleware) does.
"""
from __future__ import annotations

from typing import Optional

from aiogram import Bot
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.assistant import answer_question
from ai.classifier import classify
from ai.schemas import ClassificationResult
from backend.services import notifications as notifications_service
from backend.services import tickets as tickets_service
from backend.services import users as users_service
from bot.i18n import normalize_lang, t
from bot.keyboards import csat_keyboard, main_menu, urgent_forward_keyboard
from config.settings import settings
from database.models import (
    ContentType,
    MessageDirection,
    NotificationChannel,
    NotificationType,
    SenderType,
    Ticket,
    TicketPriority,
    TicketStatus,
    User,
)
from database.session import session_scope

_PRIORITY_MAP = {
    "critical": TicketPriority.CRITICAL,
    "high": TicketPriority.HIGH,
    "normal": TicketPriority.NORMAL,
    "low": TicketPriority.LOW,
}

ACTIVE_STATUSES = {
    TicketStatus.OPEN,
    TicketStatus.PENDING,
    TicketStatus.ASSIGNED,
    TicketStatus.WAITING_CUSTOMER,
}


# ───────────────────────────────────────────────────────────── staff
async def is_staff(session: AsyncSession, telegram_id: int) -> Optional[str]:
    """Return ``"admin"``, ``"agent"`` or ``None`` for a Telegram id."""
    if settings.is_admin(telegram_id):
        return "admin"
    if settings.is_agent(telegram_id):
        return "agent"
    from backend.services import agents as agents_service

    agent = await agents_service.get_agent_by_telegram_id(session, telegram_id)
    if agent is not None and agent.is_active:
        return "agent"
    return None


# ───────────────────────────────────────────────────────────── classification
async def classify_message(text: str, lang: str) -> ClassificationResult:
    """Classify a customer message (AI + rules). Never raises."""
    return await classify(text, normalize_lang(lang))


# ───────────────────────────────────────────────────────────── intake
async def open_ticket(
    session: AsyncSession,
    user: User,
    *,
    subject: str,
    text: str,
    classification: Optional[ClassificationResult] = None,
    forced_urgent: bool = False,
    urgency_reason: Optional[str] = None,
    content_type: ContentType = ContentType.TEXT,
    file_id: Optional[str] = None,
) -> Ticket:
    """Create a ticket, store the customer's first message and set SLA/priority."""
    # Duplicate detection: fold a repeated question into the customer's recent,
    # still-active ticket instead of opening a brand new one.
    duplicate = await tickets_service.find_duplicate(session, user.id, text)
    if duplicate is not None:
        await add_customer_followup(
            session, duplicate, text=text, content_type=content_type, file_id=file_id
        )
        if forced_urgent:
            await tickets_service.escalate_ticket(
                session,
                duplicate,
                reason=urgency_reason or "customer-marked urgent",
                to_critical=True,
            )
        return duplicate

    priority = TicketPriority.NORMAL
    category_slug: Optional[str] = None
    is_urgent = forced_urgent
    reason = urgency_reason
    confidence = None

    if classification is not None:
        priority = _PRIORITY_MAP.get(classification.priority, TicketPriority.NORMAL)
        category_slug = classification.category
        if classification.is_urgent:
            is_urgent = True
        if not reason:
            reason = classification.reason
        confidence = classification.confidence

    if forced_urgent:
        priority = TicketPriority.CRITICAL
        is_urgent = True

    ticket = await tickets_service.create_ticket(
        session,
        user,
        subject=subject,
        priority=priority,
        is_urgent=is_urgent,
        urgency_reason=reason,
        category_slug=category_slug,
        language=user.language,
        ai_summary=(classification.reason if classification else None),
        ai_confidence=confidence,
    )
    await tickets_service.add_message(
        session,
        ticket,
        direction=MessageDirection.INBOUND,
        sender_type=SenderType.CUSTOMER,
        content=text,
        content_type=content_type,
        file_id=file_id,
        user_id=user.id,
    )
    return ticket


async def add_customer_followup(
    session: AsyncSession, ticket: Ticket, *, text: str, content_type: ContentType = ContentType.TEXT, file_id: Optional[str] = None
) -> None:
    """Append a customer message to an existing ticket and reopen if needed."""
    await tickets_service.add_message(
        session,
        ticket,
        direction=MessageDirection.INBOUND,
        sender_type=SenderType.CUSTOMER,
        content=text,
        content_type=content_type,
        file_id=file_id,
        user_id=ticket.user_id,
    )
    if ticket.status == TicketStatus.WAITING_CUSTOMER:
        await tickets_service.change_status(
            session, ticket, TicketStatus.ASSIGNED, note="Customer replied"
        )
    elif ticket.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await tickets_service.change_status(
            session, ticket, TicketStatus.OPEN, note="Customer reopened by messaging"
        )


# ───────────────────────────────────────────────────────────── customer flow
def short_subject(text: str, fallback: str = "Support request") -> str:
    """A compact ticket subject derived from the customer's message."""
    cleaned = " ".join((text or "").split())
    return cleaned[:80] or fallback


async def handle_question(
    bot: Bot,
    message: Message,
    session: AsyncSession,
    user: User,
    lang: str,
    text: str,
    *,
    within_hours: bool = True,
) -> None:
    """Answer from the knowledge base, or escalate to a human with a ticket.

    This is the single implementation of the "Ask a Question" flow, shared by
    the menu button and the free-text fallback handler.
    """
    await message.answer(t("ask_processing", lang))
    result = await answer_question(session, text, lang)

    if result.answered:
        await message.answer(
            t("ask_answered", lang, answer=result.answer), reply_markup=main_menu(lang)
        )
        return

    classification = await classify_message(text, lang)
    ticket = await open_ticket(
        session,
        user,
        subject=short_subject(text),
        text=text,
        classification=classification,
    )
    await notify_admins_new_ticket(session, ticket, user)
    await alert_group(
        bot, f"🎫 New ticket {ticket.public_ref} — {user.display_name}: {ticket.subject}"
    )
    await message.answer(
        t("ask_escalated", lang, ref=ticket.public_ref), reply_markup=main_menu(lang)
    )
    if not within_hours:
        await message.answer(t("outside_hours", lang))


# ───────────────────────────────────────────────────────────── staff alerts
async def alert_group(bot: Bot, text: str, *, reply_markup=None) -> None:
    """Best-effort message to the private support group."""
    if not settings.support_group_id:
        return
    try:
        await bot.send_message(settings.support_group_id, text, reply_markup=reply_markup)
    except Exception:  # noqa: BLE001 - group may be unset/misconfigured
        pass


async def forward_urgent(bot: Bot, ticket: Ticket, user: User, *, reason: str, message_text: str = "") -> None:
    text = t(
        "urgent_forward",
        "en",
        ref=ticket.public_ref,
        name=user.display_name,
        tg=user.telegram_id,
        customer_language=user.language,
        priority=ticket.priority.value,
        reason=reason or "customer-marked urgent",
        message=message_text,
    )
    if not settings.urgent_group_id:
        logger.error("URGENT_GROUP_ID is not configured; urgent ticket %s was not forwarded", ticket.public_ref)
        return
    try:
        await bot.send_message(
            settings.urgent_group_id,
            text,
            reply_markup=urgent_forward_keyboard(ticket.id, "en"),
        )
    except Exception:
        logger.exception("Could not forward urgent ticket %s to urgent group", ticket.public_ref)


async def send_audit_log(
    bot: Bot,
    *,
    action: str,
    actor_type: str,
    actor_id: int,
    entity_type: str = "",
    entity_id: int | None = None,
    extra: dict | None = None,
) -> None:
    """Send a concise audit event to SUPPORT_GROUP_ID."""
    if not settings.support_group_id:
        logger.warning("SUPPORT_GROUP_ID is not configured; audit event %s was not forwarded", action)
        return
    details = f"\nEntity: {entity_type} #{entity_id}" if entity_type and entity_id is not None else ""
    if extra:
        details += f"\nDetails: {extra}"
    audit_text = (
        "🧾 AUDIT LOG"
        f"\nAction: {action}"
        f"\nActor: {actor_type} (ID {actor_id})"
        f"{details}"
    )
    try:
        await bot.send_message(settings.support_group_id, audit_text)
    except Exception:
        logger.exception("Could not send audit event %s to support group", action)


async def notify_admins_new_ticket(session: AsyncSession, ticket: Ticket, user: User) -> None:
    """Queue a dashboard/telegram notification for each configured admin."""
    for admin_tg in settings.admin_ids:
        await notifications_service.notify_admin(
            session,
            type=NotificationType.TICKET_CREATED,
            title=f"New ticket {ticket.public_ref}",
            body=f"{user.display_name}: {ticket.subject}",
            ticket_id=ticket.id,
        )
        _ = admin_tg  # admin telegram ids are used for group alerts; rows are informational


# ───────────────────────────────────────────────────────────── delivery
async def deliver_notifications(bot: Bot, *, limit: int = 50) -> int:
    """Send queued outbound Telegram notifications. Returns how many were sent."""
    sent = 0
    async with session_scope() as session:
        pending = await notifications_service.pending(
            session, channel=NotificationChannel.TELEGRAM, limit=limit
        )
        for note in pending:
            if note.user_id is None:
                await notifications_service.mark_sent(session, note, error="no recipient")
                continue
            user = await users_service.get_user(session, note.user_id)
            if user is None or user.is_blocked_bot:
                await notifications_service.mark_sent(session, note, error="no chat")
                continue
            lang = normalize_lang(user.language)
            reply_markup = None
            if note.type == NotificationType.FEEDBACK_REQUEST and note.ticket_id:
                text = t("csat_intro", lang, ref=note.body or "")
                reply_markup = csat_keyboard(note.ticket_id)
            elif note.type == NotificationType.AGENT_REPLY:
                text = f"💬 {note.body}"
            elif note.type == NotificationType.BROADCAST:
                text = f"📣 {note.body}"
            else:
                text = note.body or note.title
            try:
                await bot.send_message(user.telegram_id, text, reply_markup=reply_markup)
                await notifications_service.mark_sent(session, note)
                sent += 1
            except Exception as exc:  # noqa: BLE001 - delivery must not crash the loop
                await notifications_service.mark_sent(session, note, error=str(exc)[:200])
    return sent


__all__ = [
    "is_staff",
    "classify_message",
    "open_ticket",
    "add_customer_followup",
    "short_subject",
    "handle_question",
    "alert_group",
    "forward_urgent",
    "send_audit_log",
    "notify_admins_new_ticket",
    "deliver_notifications",
    "ACTIVE_STATUSES",
]
