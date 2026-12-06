"""Bot-side helpers: staff checks, ticket intake, staff alerts and delivery.

This module is the bridge between aiogram and the shared service layer. It never
commits — the caller's ``session_scope`` (opened by the DB middleware) does.
"""
from __future__ import annotations

import logging
from html import escape
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from sqlalchemy import select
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
    TicketTelegramThread,
)
from database.session import session_scope

_PRIORITY_MAP = {
    "critical": TicketPriority.CRITICAL,
    "high": TicketPriority.HIGH,
    "normal": TicketPriority.NORMAL,
    "low": TicketPriority.LOW,
}

logger = logging.getLogger(__name__)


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
    subject: Optional[str] = None,
    within_hours: bool = True,
) -> None:
    """پرسیار وەڵام بدەرەوە، یان بۆ تیمی پشتگیری تیکێت دروست بکە."""
    await message.answer(t("ask_processing", lang))

    # ئەگەر سیستەمی زانیاری هەڵەی تێدا بوو، پرسیارەکە بەبێ وەڵام مەهێڵەوە.
    try:
        result = await answer_question(session, text, lang)
    except Exception:
        logger.exception("هەڵە لە وەڵامدانی پرسیاری کڕیار")
        result = None

    if result is not None and result.answered:
        await message.answer(
            t("ask_answered", lang, answer=result.answer), reply_markup=main_menu(lang)
        )
        return

    classification = await classify_message(text, lang)
    ticket = await open_ticket(
        session,
        user,
        subject=(subject or short_subject(text))[:255],
        text=text,
        classification=classification,
    )

    # ئاگادارکردنەوەی داشبۆرد نابێت وەڵامی کڕیار ڕابگرێت.
    try:
        await notify_admins_new_ticket(session, ticket, user)
    except Exception:
        logger.exception("نەتوانرا ئاگادارکردنەوەی تیکێت تۆمار بکرێت")

    group_id = settings.urgent_group_id if ticket.is_urgent else settings.support_group_id
    delivered = await post_ticket_to_group(bot, session, ticket, user, group_id, text)

    await message.answer(
        t("ask_escalated", lang, ref=ticket.public_ref), reply_markup=main_menu(lang)
    )
    if not delivered:
        await message.answer(t("ticket_delivery_warning", lang, ref=ticket.public_ref))
    if not within_hours:
        await message.answer(t("outside_hours", lang))


# ───────────────────────────────────────────────────────────── live Telegram conversations
async def get_ticket_thread(session: AsyncSession, ticket_id: int) -> Optional[TicketTelegramThread]:
    return await session.scalar(
        select(TicketTelegramThread).where(TicketTelegramThread.ticket_id == ticket_id)
    )


async def get_thread_ticket(
    session: AsyncSession, chat_id: int, message_thread_id: int
) -> Optional[TicketTelegramThread]:
    return await session.scalar(
        select(TicketTelegramThread).where(
            TicketTelegramThread.chat_id == chat_id,
            TicketTelegramThread.message_thread_id == message_thread_id,
        )
    )


async def post_ticket_audit(
    bot: Bot,
    session: AsyncSession,
    ticket: Ticket,
    text: str,
) -> None:
    """Post all audit/notification lines only to the general Questions group."""
    target = settings.support_group_id
    if not target:
        logger.warning("Audit entry not sent: SUPPORT_GROUP_ID (Questions audit group) is not configured.")
        return
    try:
        await bot.send_message(chat_id=target, text=text)
    except Exception:
        logger.exception("Could not post audit entry for ticket %s to Questions group %s", ticket.public_ref, target)


async def post_ticket_to_group(
    bot: Bot,
    session: AsyncSession,
    ticket: Ticket,
    user: User,
    group_id: int,
    initial_message: str = "",
) -> bool:
    """تیکێت لە گرووپی دروست و تاپیکی تایبەتی خۆیدا پیشان بدە."""
    existing = await get_ticket_thread(session, ticket.id)
    if existing is None and not group_id:
        logger.error("گرووپی پشتگیری بۆ تیکێتی %s دیاری نەکراوە.", ticket.public_ref)
        return False

    customer_label = f"@{user.username}" if user.username else user.display_name
    urgency_icon = "🚨" if ticket.is_urgent else "🎫"
    priority_icon = "🔴" if ticket.priority in {TicketPriority.CRITICAL, TicketPriority.HIGH} else "🟢"
    card = (
        f"{urgency_icon} <b>تیکێتی نوێ · {escape(ticket.public_ref)}</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👤 <b>کڕیار:</b> {escape(customer_label)}\n"
        f"🆔 <b>ناسنامە:</b> <code>{user.telegram_id}</code>\n"
        f"{priority_icon} <b>پێشینە:</b> {escape(ticket.priority.value)}\n"
        f"📝 <b>بابەت:</b> {escape(ticket.subject)}\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{escape((initial_message or ticket.subject)[:2500])}"
    )
    keyboard = urgent_forward_keyboard(ticket.id, "ckb")

    # تاپیکی کۆن لە گرووپی خۆی دەمێنێتەوە؛ ژمارەی تاپیک لە گرووپی نوێ بەکارمەهێنە.
    if existing is not None:
        try:
            await bot.send_message(
                existing.chat_id,
                card,
                message_thread_id=existing.message_thread_id,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
            return True
        except Exception:
            logger.exception("ناردنی نامە بۆ تاپیکی کۆنی %s سەرکەوتوو نەبوو؛ هیچ نامەیەک لە گرووپی سەرەکی نانێردرێت", ticket.public_ref)
            return False

    try:
        topic = await bot.create_forum_topic(
            chat_id=group_id,
            name=f"{urgency_icon} {ticket.public_ref} · {ticket.subject[:45]}",
        )
        thread = TicketTelegramThread(
            ticket_id=ticket.id,
            chat_id=group_id,
            message_thread_id=topic.message_thread_id,
        )
        session.add(thread)
        await session.flush()
        await bot.send_message(
            group_id,
            card,
            message_thread_id=topic.message_thread_id,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        logger.info("تاپیکی %s بۆ تیکێتی %s دروستکرا", topic.message_thread_id, ticket.public_ref)
        await post_ticket_audit(
            bot,
            session,
            ticket,
            f"🆕 تیکێتی نوێ: {ticket.public_ref} | کڕیار: {customer_label} | بابەت: {ticket.subject}",
        )
        return True
    except Exception:
        logger.exception("دروستکردنی تاپیک بۆ %s سەرکەوتوو نەبوو؛ بە مەبەست هیچ نامەیەک لە گرووپی سەرەکی نانێردرێت", ticket.public_ref)
        return False


async def forward_customer_message(
    bot: Bot,
    session: AsyncSession,
    ticket: Ticket,
    user: User,
    source_message: Message,
    *,
    content: str,
    content_type: ContentType = ContentType.TEXT,
    file_id: Optional[str] = None,
) -> bool:
    """Store a customer follow-up and copy it into the ticket's staff topic."""
    thread = await get_ticket_thread(session, ticket.id)
    if thread is None:
        group_id = settings.urgent_group_id if ticket.is_urgent else settings.support_group_id
        await post_ticket_to_group(bot, session, ticket, user, group_id, content)
        thread = await get_ticket_thread(session, ticket.id)
    if thread is None:
        return False
    await tickets_service.add_message(
        session, ticket, direction=MessageDirection.INBOUND,
        sender_type=SenderType.CUSTOMER, content=content,
        content_type=content_type, file_id=file_id, user_id=user.id,
        telegram_message_id=source_message.message_id,
    )
    if ticket.status == TicketStatus.WAITING_CUSTOMER:
        await tickets_service.change_status(
            session, ticket, TicketStatus.ASSIGNED, note="Customer replied in live conversation"
        )
    try:
        await bot.copy_message(
            chat_id=thread.chat_id,
            from_chat_id=source_message.chat.id,
            message_id=source_message.message_id,
            message_thread_id=thread.message_thread_id,
        )
        return True
    except TelegramBadRequest as exc:
        # ئەگەر تاپیک سڕدرابێتەوە، تاپیکی نوێ دروست بکە و نامەکە لەدەست مەدە.
        if "message thread not found" not in str(exc).lower():
            logger.exception("ناردنی نامەی کڕیار بۆ تیکێتی %s سەرکەوتوو نەبوو", ticket.public_ref)
            return False

        logger.warning(
            "تاپیکی تیکێتی %s نەدۆزرایەوە؛ تاپیکی نوێ دروست دەکرێت",
            ticket.public_ref,
        )
        group_id = thread.chat_id
        await session.delete(thread)
        await session.flush()

        await post_ticket_to_group(bot, session, ticket, user, group_id, content)
        replacement = await get_ticket_thread(session, ticket.id)
        try:
            if replacement is not None:
                await bot.copy_message(
                    chat_id=replacement.chat_id,
                    from_chat_id=source_message.chat.id,
                    message_id=source_message.message_id,
                    message_thread_id=replacement.message_thread_id,
                )
            else:
                # گرووپەکە ئەگەر تاپیک پشتگیری نەکات، نامەکە لە گرووپی سەرەکی بنێرە.
                await bot.copy_message(
                    chat_id=group_id,
                    from_chat_id=source_message.chat.id,
                    message_id=source_message.message_id,
                )
            return True
        except Exception:
            logger.exception(
                "نەتوانرا نامەی کڕیار دوای نوێکردنەوەی تاپیک بنێردرێت؛ تیکێت %s",
                ticket.public_ref,
            )
            return False


# ───────────────────────────────────────────────────────────── staff alerts
async def alert_group(
    bot: Bot, text: str, *, reply_markup=None, group_id: Optional[int] = None
) -> None:
    """Send a staff alert to the selected group and log delivery failures."""
    target_group_id = group_id or settings.support_group_id
    if not target_group_id:
        logger.warning("Support alert not sent: no group ID is configured.")
        return
    try:
        await bot.send_message(target_group_id, text, reply_markup=reply_markup)
        logger.info("Support alert delivered to group %s", target_group_id)
    except Exception:  # noqa: BLE001 - keep bot processing other updates
        logger.exception("Could not deliver support alert to group %s", target_group_id)


async def forward_urgent(bot: Bot, session: AsyncSession, ticket: Ticket, user: User, *, reason: str, message_text: str = "") -> None:
    text = t(
        "urgent_forward",
        "ckb",
        ref=ticket.public_ref,
        name=user.display_name,
        tg=user.telegram_id,
        user_language="کوردی",
        priority=ticket.priority.value,
        reason=reason or "داواکاری بەپەلە",
        message=message_text,
    )
    await post_ticket_to_group(
        bot, session, ticket, user, settings.urgent_group_id, message_text
    )



async def send_audit_log(
    bot: Bot, *, action: str, actor_type: str, actor_id: int,
    entity_type: str = "", entity_id: int | None = None, extra: dict | None = None,
) -> None:
    """Send staff audit events to SUPPORT_GROUP_ID, never to the urgent group."""
    if not settings.support_group_id:
        logger.warning("SUPPORT_GROUP_ID is not configured; audit event %s was not forwarded", action)
        return
    details = f"\\nEntity: {entity_type} #{entity_id}" if entity_type and entity_id is not None else ""
    if extra:
        details += f"\\nDetails: {extra}"
    try:
        await bot.send_message(settings.support_group_id, "🧾 AUDIT LOG" + f"\\nAction: {action}\\nActor: {actor_type} (ID {actor_id})" + details)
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
            # Automatic customer follow-up reminders are disabled.
            # Mark old queued reminders as handled without sending them.
            if note.type == NotificationType.FOLLOW_UP:
                await notifications_service.mark_sent(session, note)
                continue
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
    "get_ticket_thread",
    "get_thread_ticket",
    "post_ticket_to_group",
    "forward_customer_message",
    "alert_group",
    "forward_urgent",
    "send_audit_log",
    "notify_admins_new_ticket",
    "deliver_notifications",
    "ACTIVE_STATUSES",
]
