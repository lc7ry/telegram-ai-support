"""Staff handlers: the 13 Telegram admin commands and urgent take-ownership.

Commands: /admin /stats /tickets /urgent /assign /reply /close /reopen
          /ban /unban /broadcast /agents /help (customer help lives in start).
Every handler is gated by :class:`IsAgent` (any support staff) or
:class:`IsAdmin` (owners/admins only) and records an audit entry.
"""
from __future__ import annotations

import logging

from typing import Optional

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services import agents as agents_service
from backend.services import analytics
from backend.services import audit as audit_service
from backend.services import notifications as notifications_service
from backend.services import tickets as tickets_service
from backend.services import users as users_service
from bot import services as bot_services
from bot.filters import IsAdmin, IsAgent
from bot.i18n import normalize_lang, t, variants
from config.settings import settings
from database.models import (
    MessageDirection,
    NotificationChannel,
    NotificationType,
    SenderType,
    Ticket,
    TicketPriority,
    TicketStatus,
    User,
    AuditLog,
    ContentType,
)

logger = logging.getLogger(__name__)

router = Router(name="admin")

_STATUS_ALIASES = {
    "open": TicketStatus.OPEN,
    "pending": TicketStatus.PENDING,
    "assigned": TicketStatus.ASSIGNED,
    "waiting": TicketStatus.WAITING_CUSTOMER,
    "waiting_customer": TicketStatus.WAITING_CUSTOMER,
    "resolved": TicketStatus.RESOLVED,
    "resolve": TicketStatus.RESOLVED,
    "closed": TicketStatus.CLOSED,
    "close": TicketStatus.CLOSED,
}


def _tail(message: Message) -> list[str]:
    return (message.text or "").split()[1:]


def _actor(message: Message) -> tuple[str, int]:
    tg_id = message.from_user.id if message.from_user else 0
    return ("admin" if settings.is_admin(tg_id) else "agent", tg_id)


def _ticket_line(ticket: Ticket) -> str:
    return (
        f"• {ticket.public_ref} [{ticket.priority.value}] {ticket.status.value}"
        f" — {(ticket.subject or '')[:48]}"
    )


def _parse_status(value: str) -> Optional[TicketStatus]:
    return _STATUS_ALIASES.get(value.strip().lower())


# ───────────────────────────────────────────────────────── help / stats

# ───────────────────────────────────────────────────────────── diagnostics
@router.message(Command("myid"))
async def cmd_myid(message: Message) -> None:
    """Show the sender's Telegram user ID in private chats and groups."""
    if message.from_user is None:
        await message.answer("Your Telegram user ID is unavailable for this message.")
        return
    await message.answer(f"Your Telegram ID: `{message.from_user.id}`")


@router.message(Command("chatid"))
async def cmd_chatid(message: Message) -> None:
    """Show the current chat ID, useful for configuring group routing."""
    await message.answer(f"Chat ID: `{message.chat.id}`\nChat type: {message.chat.type}")

@router.message(Command("topicid"), IsAgent())
async def cmd_topicid(message: Message) -> None:
    """Show the forum topic thread ID for the current message."""
    if message.chat.type not in {"supergroup", "group"}:
        await message.answer("Run /topicid inside the forum topic in your Customers group.")
        return
    if message.message_thread_id is None:
        await message.answer(
            f"This is the group chat, not a topic.\nGroup ID: `{message.chat.id}`\n"
            "Open the New Account or Deposit topic and send /topicid there."
        )
        return
    await message.answer(
        f"Group ID: `{message.chat.id}`\nTopic ID: `{message.message_thread_id}`"
    )


@router.message(Command("admin"), IsAgent())
async def cmd_admin(message: Message) -> None:
    await message.answer(t("admin_help", "en"))


@router.message(Command("stats"), IsAgent())
async def cmd_stats(message: Message, session: AsyncSession) -> None:
    data = await analytics.overview(session)
    await message.answer(
        t(
            "stats_header",
            "en",
            total=data["total_tickets"],
            open=data["open_tickets"],
            urgent=data["urgent_tickets"],
            resolved=data["resolved_tickets"],
            overdue=data["overdue_tickets"],
            followup=data["awaiting_followup"],
            users=data["total_users"],
            agents=data["active_agents"],
        )
    )


# ───────────────────────────────────────────────────────── ticket lists
@router.message(Command("tickets"), IsAgent())
async def cmd_tickets(message: Message, session: AsyncSession) -> None:
    args = _tail(message)
    status: Optional[TicketStatus] = None
    is_urgent: Optional[bool] = None
    label = "all"
    if args:
        token = args[0].lower()
        if token in {"urgent", "escalated"}:
            is_urgent = True
            label = "urgent"
        else:
            status = _parse_status(token)
            if status is not None:
                label = status.value

    rows = await tickets_service.list_tickets(
        session, status=status, is_urgent=is_urgent, limit=15, order="priority"
    )
    if not rows:
        await message.answer(t("no_tickets", "en"))
        return
    lines = [f"📋 Tickets ({label}):"] + [_ticket_line(tk) for tk in rows]
    await message.answer("\n".join(lines))


@router.message(Command("urgent"), IsAgent())
async def cmd_urgent(message: Message, session: AsyncSession) -> None:
    rows = await tickets_service.list_tickets(
        session, is_urgent=True, active_only=True, limit=15, order="priority"
    )
    if not rows:
        await message.answer(t("no_tickets", "en"))
        return
    lines = [t("urgent_header", "en")] + [_ticket_line(tk) for tk in rows]
    await message.answer("\n".join(lines))


# ───────────────────────────────────────────────────────── assignment / reply
@router.message(Command("assign"), IsAgent())
async def cmd_assign(message: Message, session: AsyncSession) -> None:
    args = _tail(message)
    if not args:
        await message.answer(t("assign_usage", "en"))
        return

    ticket = await tickets_service.get_ticket_by_ref(session, args[0])
    if ticket is None:
        await message.answer(t("admin_notfound", "en", ref=args[0].upper()))
        return

    agent = None
    if len(args) > 1:
        agent = await agents_service.get_agent_by_name(session, " ".join(args[1:]))
    if agent is None:
        agent = await agents_service.pick_best_agent(session)
    if agent is None:
        await message.answer("⚠️ No available agent to assign.")
        return

    actor_type, actor_id = _actor(message)
    await tickets_service.assign_ticket(
        session, ticket, agent_id=agent.id, note=f"Assigned via bot by {actor_id}"
    )
    await audit_service.log_action(
        session,
        action="ticket.assign",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket.id,
        extra={"agent_id": agent.id},
    )
    await bot_services.send_audit_log(
        message.bot, action="ticket.assign", actor_type=actor_type, actor_id=actor_id,
        entity_type="ticket", entity_id=ticket.id, extra={"agent_id": agent.id},
    )
    await message.answer(t("assign_ok", "en", ref=ticket.public_ref, agent=agent.name))


@router.message(Command("reply"), IsAgent())
async def cmd_reply(message: Message, session: AsyncSession, bot: Bot) -> None:
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        await message.answer(t("reply_usage", "en"))
        return
    ref, body = parts[1], parts[2].strip()

    ticket = await tickets_service.get_ticket_by_ref(session, ref)
    if ticket is None:
        await message.answer(t("admin_notfound", "en", ref=ref.upper()))
        return

    actor_type, actor_id = _actor(message)
    agent = await agents_service.get_agent_by_telegram_id(session, actor_id)
    await tickets_service.add_message(
        session,
        ticket,
        direction=MessageDirection.OUTBOUND,
        sender_type=SenderType.AGENT if agent else SenderType.ADMIN,
        content=body,
        agent_id=agent.id if agent else None,
    )
    if ticket.status in {TicketStatus.OPEN, TicketStatus.PENDING, TicketStatus.ASSIGNED}:
        await tickets_service.set_waiting_customer(session, ticket)

    user = await users_service.get_user(session, ticket.user_id)
    if user is not None and not user.is_blocked_bot:
        try:
            await bot.send_message(user.telegram_id, f"💬 {body}")
        except Exception:  # noqa: BLE001 - customer may have blocked the bot
            pass

    await audit_service.log_action(
        session,
        action="ticket.reply",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket.id,
    )
    await bot_services.send_audit_log(
        message.bot, action="ticket.reply", actor_type=actor_type, actor_id=actor_id,
        entity_type="ticket", entity_id=ticket.id, extra=None,
    )
    await message.answer(t("reply_ok", "en", ref=ticket.public_ref))


# ───────────────────────────────────────────────────────── close / reopen
@router.message(Command("close"), IsAgent())
async def cmd_close(message: Message, session: AsyncSession) -> None:
    args = _tail(message)
    if not args:
        await message.answer("Usage: /close <ref>")
        return
    ticket = await tickets_service.get_ticket_by_ref(session, args[0])
    if ticket is None:
        await message.answer(t("admin_notfound", "en", ref=args[0].upper()))
        return

    actor_type, actor_id = _actor(message)
    await tickets_service.close_ticket(
        session, ticket, note=f"Closed via bot by {actor_id}"
    )
    # Invite CSAT feedback for the resolved conversation.
    await notifications_service.notify_customer(
        session,
        type=NotificationType.FEEDBACK_REQUEST,
        title=f"Rate ticket {ticket.public_ref}",
        body=ticket.public_ref,
        user_id=ticket.user_id,
        ticket_id=ticket.id,
    )
    await audit_service.log_action(
        session,
        action="ticket.close",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket.id,
    )
    await bot_services.send_audit_log(
        message.bot, action="ticket.close", actor_type=actor_type, actor_id=actor_id,
        entity_type="ticket", entity_id=ticket.id, extra=None,
    )
    await message.answer(t("close_ok", "en", ref=ticket.public_ref))


@router.message(Command("reopen"), IsAgent())
async def cmd_reopen(message: Message, session: AsyncSession) -> None:
    args = _tail(message)
    if not args:
        await message.answer("Usage: /reopen <ref>")
        return
    ticket = await tickets_service.get_ticket_by_ref(session, args[0])
    if ticket is None:
        await message.answer(t("admin_notfound", "en", ref=args[0].upper()))
        return

    actor_type, actor_id = _actor(message)
    await tickets_service.reopen_ticket(
        session, ticket, note=f"Reopened via bot by {actor_id}"
    )
    await audit_service.log_action(
        session,
        action="ticket.reopen",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="ticket",
        entity_id=ticket.id,
    )
    await bot_services.send_audit_log(
        message.bot, action="ticket.reopen", actor_type=actor_type, actor_id=actor_id,
        entity_type="ticket", entity_id=ticket.id, extra=None,
    )
    await message.answer(t("reopen_ok", "en", ref=ticket.public_ref))


# ───────────────────────────────────────────────────────── ban / unban

# ───────────────────────────────────────── admin-only audit and closed tickets
@router.message(Command("audit"), IsAdmin())
@router.message(F.text.in_(variants("btn_audit")), IsAdmin())
async def cmd_audit(message: Message, session: AsyncSession) -> None:
    """Show recent audit activity to administrators only."""
    rows = await audit_service.recent_logs(session, limit=20)
    if not rows:
        await message.answer("🧾 No audit entries were found.")
        return
    lines = ["🧾 Recent audit activity"]
    for row in rows:
        extra = row.extra if isinstance(row.extra, dict) else {}
        stamp = row.created_at.strftime("%Y-%m-%d %H:%M") if row.created_at else "—"
        actor = str(extra.get("username") or extra.get("display_name") or row.actor_id or row.actor_type)
        content = str(extra.get("content") or extra.get("reason") or "").replace("\\n", " ")[:180]
        lines.append(f"\\n#{row.id} · {stamp}\\n{row.action} · {actor}\\n{content}")
    await message.answer("\\n".join(lines)[:3900])


@router.message(Command("closed"), IsAdmin())
@router.message(F.text.in_(variants("btn_closed_tickets")), IsAdmin())
async def cmd_closed_tickets(message: Message, session: AsyncSession) -> None:
    rows = (
        await session.scalars(
            select(Ticket)
            .where(Ticket.status.in_([TicketStatus.RESOLVED, TicketStatus.CLOSED]))
            .options(selectinload(Ticket.user))
            .order_by(Ticket.closed_at.desc(), Ticket.updated_at.desc())
            .limit(15)
        )
    ).all()
    if not rows:
        await message.answer("📁 No closed tickets were found.")
        return
    buttons = []
    for ticket in rows:
        label = f"{ticket.public_ref} · {ticket.subject[:35]} · {ticket.status.value}"[:64]
        buttons.append([InlineKeyboardButton(text=label, callback_data=f"closed_transcript:{ticket.id}")])
    await message.answer(
        "📁 Closed tickets — choose one to view its transcript:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(F.data.startswith("closed_transcript:"), IsAdmin())
async def show_closed_transcript(callback: CallbackQuery, session: AsyncSession) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer("Invalid ticket ID.", show_alert=True)
        return
    ticket = await tickets_service.load_ticket(session, ticket_id)
    if ticket is None or ticket.status not in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await callback.answer("Closed ticket not found.", show_alert=True)
        return
    await callback.answer()
    customer = ticket.user
    customer_name = f"@{customer.username}" if customer and customer.username else (customer.display_name if customer else "Unknown customer")
    header = (
        f"📄 TRANSCRIPT · {ticket.public_ref}\\nSubject: {ticket.subject}\\n"
        f"Customer: {customer_name}\\nStatus: {ticket.status.value}\\n"
        f"Created: {ticket.created_at.strftime('%Y-%m-%d %H:%M') if ticket.created_at else '—'}\\n"
        f"Closed: {ticket.closed_at.strftime('%Y-%m-%d %H:%M') if ticket.closed_at else '—'}\\n"
        "━━━━━━━━━━━━━━━━━━"
    )
    chunks, current = [], header
    for item in ticket.messages:
        stamp = item.created_at.strftime("%Y-%m-%d %H:%M") if item.created_at else "—"
        direction = "CUSTOMER" if item.direction == MessageDirection.INBOUND else "STAFF"
        body = (item.content or item.caption or "").strip() or f"[{item.content_type.value}]"
        line = f"\\n\\n[{stamp}] {direction} · {item.content_type.value}\\n{body[:1200]}"
        if len(current) + len(line) > 3600:
            chunks.append(current)
            current = f"📄 {ticket.public_ref} · transcript (continued)" + line
        else:
            current += line
    chunks.append(current)
    if callback.message is not None:
        for chunk in chunks:
            await callback.message.answer(chunk[:3900])


async def _resolve_user(session: AsyncSession, token: str) -> Optional[User]:
    token = token.strip()
    if token.startswith("@"):
        return await session.scalar(
            select(User).where(func.lower(User.username) == token[1:].lower())
        )
    try:
        return await users_service.get_user_by_telegram_id(session, int(token))
    except ValueError:
        return await session.scalar(
            select(User).where(func.lower(User.username) == token.lower())
        )


@router.message(Command("ban"), IsAdmin())
async def cmd_ban(message: Message, session: AsyncSession) -> None:
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 2:
        await message.answer(t("ban_usage", "en"))
        return
    user = await _resolve_user(session, parts[1])
    if user is None:
        await message.answer("⚠️ Customer not found.")
        return
    reason = parts[2].strip() if len(parts) > 2 else "Banned via bot"
    await users_service.ban_user(session, user, reason)
    actor_type, actor_id = _actor(message)
    await audit_service.log_action(
        session,
        action="customer.ban",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="user",
        entity_id=user.id,
        extra={"reason": reason},
    )
    await bot_services.send_audit_log(
        message.bot, action="customer.ban", actor_type=actor_type, actor_id=actor_id,
        entity_type="user", entity_id=user.id, extra={"reason": reason},
    )
    await message.answer(t("ban_ok", "en", who=user.display_name))


@router.message(Command("unban"), IsAdmin())
async def cmd_unban(message: Message, session: AsyncSession) -> None:
    args = _tail(message)
    if not args:
        await message.answer(t("ban_usage", "en"))
        return
    user = await _resolve_user(session, args[0])
    if user is None:
        await message.answer("⚠️ Customer not found.")
        return
    await users_service.unban_user(session, user)
    actor_type, actor_id = _actor(message)
    await audit_service.log_action(
        session,
        action="customer.unban",
        actor_type=actor_type,
        actor_id=actor_id,
        entity_type="user",
        entity_id=user.id,
    )
    await bot_services.send_audit_log(
        message.bot, action="customer.unban", actor_type=actor_type, actor_id=actor_id,
        entity_type="user", entity_id=user.id, extra=None,
    )
    await message.answer(t("unban_ok", "en", who=user.display_name))


# ───────────────────────────────────────────────────────── broadcast
@router.message(Command("broadcast"), IsAdmin())
async def cmd_broadcast(message: Message, session: AsyncSession) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(t("broadcast_usage", "en"))
        return
    body = parts[1].strip()

    recipients = await users_service.list_users(session, banned=False, limit=1000)
    sent = 0
    for recipient in recipients:
        if recipient.is_blocked_bot:
            continue
        await notifications_service.notify_customer(
            session,
            type=NotificationType.BROADCAST,
            title="Broadcast",
            body=body,
            user_id=recipient.id,
        )
        sent += 1

    actor_type, actor_id = _actor(message)
    await audit_service.log_action(
        session,
        action="broadcast.send",
        actor_type=actor_type,
        actor_id=actor_id,
        extra={"recipients": sent},
    )
    await bot_services.send_audit_log(
        message.bot, action="broadcast.send", actor_type=actor_type, actor_id=actor_id,
        entity_type="", entity_id=None, extra={"recipients": sent},
    )
    await message.answer(t("broadcast_ok", "en", count=sent))


# ───────────────────────────────────────────────────────── agents
@router.message(Command("agents"), IsAgent())
async def cmd_agents(message: Message, session: AsyncSession) -> None:
    agents = await agents_service.list_agents(session, active_only=False)
    if not agents:
        await message.answer(t("agents_empty", "en"))
        return
    loads = await agents_service.agent_open_counts(session)
    lines = [t("agents_header", "en")]
    for agent in agents:
        dot = "🟢" if agent.is_active else "⚪"
        handle = f" (@{agent.username})" if agent.username else ""
        lines.append(f"• {dot} {agent.name}{handle} — {loads.get(agent.id, 0)} open")
    await message.answer("\n".join(lines))


# ───────────────────────────────────────────────────────── take ownership
def _ticket_action_keyboard(ticket: Ticket) -> InlineKeyboardMarkup:
    if ticket.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🔓 تیکێت بکەرەوە", callback_data=f"reopen_ticket:{ticket.id}")
        ]])
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ داخستن و هێشتنەوە", callback_data=f"close_keep:{ticket.id}"),
        InlineKeyboardButton(text="🗑 داخستن و سڕینەوە", callback_data=f"delete_ticket:{ticket.id}"),
    ]])


@router.callback_query(F.data.startswith("own:"))
async def on_take_ownership(
    callback: CallbackQuery, session: AsyncSession, bot: Bot
) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return

    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer("تیکێتەکە نەدۆزرایەوە.", show_alert=True)
        return

    tg = callback.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        await callback.answer("تۆ وەک کارمەندی پشتگیری تۆمار نەکراویت. تکایە داوا لە ئەدمین بکە زیادت بکات.", show_alert=True)
        return

    name = tg.full_name or (f"@{tg.username}" if tg.username else "کارمەندی پشتگیری")
    agent = await agents_service.get_or_create_agent(
        session, tg.id, name, username=tg.username
    )
    agent_label = f"{agent.name} (@{agent.username})" if agent.username else agent.name
    if (
        ticket.assigned_agent_id is not None
        and ticket.assigned_agent_id != agent.id
        and not settings.is_admin(tg.id)
    ):
        await callback.answer("ئەم تیکێتە پێشتر لەلایەن کارمەندێکی ترەوە وەرگیراوە.", show_alert=True)
        return
    await tickets_service.assign_ticket(
        session, ticket, agent_id=agent.id, note="Taken via Telegram support group"
    )

    user = await users_service.get_user(session, ticket.user_id)
    if user is not None and not user.is_blocked_bot:
        await notifications_service.notify_customer(
            session,
            type=NotificationType.AGENT_REPLY,
            title=f"Agent assigned {ticket.public_ref}",
            body=t("owner_taken_customer", normalize_lang(user.language), ref=ticket.public_ref),
            user_id=user.id,
            ticket_id=ticket.id,
        )

    await audit_service.log_action(
        session,
        action="ticket.take",
        actor_type="agent",
        actor_id=tg.id,
        entity_type="ticket",
        entity_id=ticket.id,
        extra={"agent_id": agent.id},
    )
    await callback.answer(t("owner_taken", "ckb", agent=agent_label))
    close_keyboard = _ticket_action_keyboard(ticket)
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=close_keyboard)
            await bot.send_message(
                chat_id=callback.message.chat.id,
                message_thread_id=callback.message.message_thread_id,
                text=(
                    f"🙋 تیکێتی {ticket.public_ref} وەرگیرا لەلایەن: {agent_label}.\n"
                    "بۆ وەڵامدانەوە بە کڕیار، نامەکەت لەم بابەتەدا بنووسە. "
                    "دەتوانیت تیکێتەکە دابخەیت یان بیسڕیتەوە."
                ),
            )
    except Exception:  # noqa: BLE001
        pass
    await bot_services.post_ticket_audit(
        bot, session, ticket,
        f"🙋 تیکێتی {ticket.public_ref} وەرگیرا لەلایەن: {agent_label}",
    )


@router.callback_query(F.data.startswith("close_keep:"))
@router.callback_query(F.data.startswith("close_ticket:"))
async def on_close_ticket_button(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return
    tg = callback.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        await callback.answer("⛔ تەنها کارمەندانی پشتگیری دەتوانن تیکێت دابخەن.", show_alert=True)
        return
    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer("تیکێتەکە نەدۆزرایەوە.", show_alert=True)
        return
    if ticket.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await callback.answer("ئەم تیکێتە پێشتر داخراوە.", show_alert=True)
        return
    await tickets_service.close_ticket(session, ticket, note="داخرا و هێڵرایەوە")
    await notifications_service.notify_customer(
        session, type=NotificationType.FEEDBACK_REQUEST,
        title=f"هەڵسەنگاندنی تیکێتی {ticket.public_ref}",
        body=ticket.public_ref, user_id=ticket.user_id, ticket_id=ticket.id,
    )
    await audit_service.log_action(
        session, action="ticket.close", actor_type="agent", actor_id=tg.id,
        entity_type="ticket", entity_id=ticket.id,
    )
    closer = tg.full_name or (f"@{tg.username}" if tg.username else "کارمەندی پشتگیری")
    if tg.username:
        closer = f"{closer} (@{tg.username})"
    await bot_services.post_ticket_audit(
        bot, session, ticket,
        f"🔒 تیکێتی {ticket.public_ref} داخرا لەلایەن: {closer}",
    )
    customer = await users_service.get_user(session, ticket.user_id)
    if customer is not None and not customer.is_blocked_bot:
        try:
            await bot.send_message(
                customer.telegram_id,
                t("ticket_closed_notice", normalize_lang(customer.language), ref=ticket.public_ref, subject=ticket.subject),
            )
        except Exception:
            logger.exception("نەتوانرا ئاگاداری داخستنی تیکێت بۆ کڕیار بنێردرێت: %s", ticket.public_ref)
    await callback.answer("تیکێتەکە داخرا و هێڵرایەوە.")
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=_ticket_action_keyboard(ticket))
            await callback.message.answer(f"🔒 تیکێتی {ticket.public_ref} داخرا و مێژووی گفتوگۆکەی پارێزرا.")
    except Exception:
        pass


@router.callback_query(F.data.startswith("deposit_done:"))
async def on_deposit_completed(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Invalid request.", show_alert=True)
        return
    tg = callback.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        await callback.answer("Only authorized staff can confirm deposits.", show_alert=True)
        return
    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None or not (ticket.subject or "").lower().startswith("deposit:"):
        await callback.answer("Deposit request not found.", show_alert=True)
        return
    if ticket.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await callback.answer("This deposit request is already completed or closed.", show_alert=True)
        return
    customer = await users_service.get_user(session, ticket.user_id)
    if customer is None or customer.is_blocked_bot:
        await callback.answer("Customer cannot receive bot notifications.", show_alert=True)
        return
    customer_lang = normalize_lang(customer.language)
    try:
        await bot.send_message(
            customer.telegram_id,
            t("deposit_completed_notice", customer_lang, ref=ticket.public_ref),
        )
    except Exception:
        logger.exception("Could not notify customer about completed deposit %s", ticket.public_ref)
        await callback.answer("Could not notify the customer; the request remains open.", show_alert=True)
        return
    await tickets_service.close_ticket(session, ticket, note=f"Deposit completed by staff {tg.id}")
    await audit_service.log_action(
        session, action="deposit.completed",
        actor_type="admin" if settings.is_admin(tg.id) else "agent",
        actor_id=tg.id, entity_type="ticket", entity_id=ticket.id,
    )
    await bot_services.post_ticket_audit(
        bot, session, ticket,
        f"Deposit {ticket.public_ref} completed by {tg.full_name or tg.id}; customer notified.",
    )
    await callback.answer("Deposit completed. Customer notified.")
    if callback.message is not None:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.message.reply("Deposit completed. The customer has been notified.")
        except Exception:
            pass


@router.callback_query(F.data.startswith("delete_ticket:"))
async def on_delete_ticket_request(callback: CallbackQuery, session: AsyncSession) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return
    if await bot_services.is_staff(session, callback.from_user.id) is None:
        await callback.answer("⛔ مۆڵەتت نییە.", show_alert=True)
        return
    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer("تیکێتەکە نەدۆزرایەوە.", show_alert=True)
        return
    confirm = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🗑 بەڵێ، بیسڕەوە", callback_data=f"confirm_delete_ticket:{ticket.id}"),
        InlineKeyboardButton(text="↩ نەخێر", callback_data=f"cancel_delete_ticket:{ticket.id}"),
    ]])
    await callback.answer()
    if callback.message is not None:
        await callback.message.answer(
            f"⚠️ دڵنیایت؟ تیکێتی {ticket.public_ref} و هەموو مێژووی گفتوگۆکەی دەسڕدرێتەوە. ئەم کردارە ناگەڕێتەوە.",
            reply_markup=confirm,
        )


@router.callback_query(F.data.startswith("cancel_delete_ticket:"))
async def on_cancel_delete_ticket(callback: CallbackQuery) -> None:
    await callback.answer("سڕینەوە هەڵوەشێنرایەوە.")
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass


@router.callback_query(F.data.startswith("confirm_delete_ticket:"))
async def on_confirm_delete_ticket(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return
    tg = callback.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        await callback.answer("⛔ مۆڵەتت نییە.", show_alert=True)
        return
    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer("تیکێتەکە پێشتر سڕاوەتەوە.", show_alert=True)
        return
    thread = await bot_services.get_ticket_thread(session, ticket.id)
    try:
        if thread is not None:
            await bot.delete_forum_topic(chat_id=thread.chat_id, message_thread_id=thread.message_thread_id)
            await session.delete(thread)
        await audit_service.log_action(
            session, action="ticket.delete",
            actor_type="admin" if settings.is_admin(tg.id) else "agent",
            actor_id=tg.id, entity_type="ticket", entity_id=ticket.id,
            extra={"public_ref": ticket.public_ref, "subject": ticket.subject},
        )
        await session.delete(ticket)
        await session.flush()
    except Exception as exc:
        await callback.answer(f"نەتوانرا تیکێتەکە بسڕدرێتەوە: {str(exc)[:120]}", show_alert=True)
        return
    await callback.answer("تیکێت و مێژووی گفتوگۆکە سڕانەوە.")
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=None)
            await callback.message.answer(f"🗑 تیکێتی {ticket.public_ref} بە تەواوی سڕایەوە.")
    except Exception:
        pass


@router.callback_query(F.data.startswith("reopen_ticket:"))
async def on_reopen_ticket_button(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return
    tg = callback.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        await callback.answer("تەنها کارمەندانی پشتگیری دەتوانن تیکێت بکەنەوە.", show_alert=True)
        return
    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer("Ticket not found", show_alert=True)
        return
    await tickets_service.reopen_ticket(session, ticket, note=f"Reopened from Telegram by {tg.id}")
    customer = await users_service.get_user(session, ticket.user_id)
    if customer is not None and not customer.is_blocked_bot:
        customer_lang = normalize_lang(customer.language)
        await notifications_service.notify_customer(
            session,
            type=NotificationType.AGENT_REPLY,
            title=f"Ticket reopened {ticket.public_ref}",
            body=t(
                "ticket_status_notice", customer_lang,
                ref=ticket.public_ref, subject=ticket.subject,
                status=t("status_open", customer_lang),
            ),
            user_id=customer.id,
            ticket_id=ticket.id,
        )
    await audit_service.log_action(
        session, action="ticket.reopen", actor_type="agent", actor_id=tg.id,
        entity_type="ticket", entity_id=ticket.id,
    )
    opener = tg.full_name or (f"@{tg.username}" if tg.username else "کارمەندی پشتگیری")
    if tg.username:
        opener = f"{opener} (@{tg.username})"
    await bot_services.post_ticket_audit(
        bot, session, ticket,
        f"🔓 تیکێتی {ticket.public_ref} کرایەوە لەلایەن: {opener}",
    )
    await callback.answer("تیکێتەکە کرایەوە.")
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=_ticket_action_keyboard(ticket))
            await callback.message.answer(f"🔓 تیکێتی {ticket.public_ref} دووبارە کرایەوە و گفتوگۆکە چالاکە.")
    except Exception:  # noqa: BLE001
        pass


# ───────────────────────────────────────────────────────────── admin-only topic reset
@router.message(Command("clearchat"), IsAdmin())
async def cmd_clearchat(message: Message, session: AsyncSession, bot: Bot) -> None:
    if message.chat.type != "supergroup" or message.message_thread_id is None:
        await message.answer("Use /clearchat inside the ticket's forum topic.")
        return
    thread = await bot_services.get_thread_ticket(session, message.chat.id, message.message_thread_id)
    if thread is None:
        await message.answer("This topic is not linked to a support ticket.")
        return
    ticket = await tickets_service.get_ticket(session, thread.ticket_id)
    if ticket is None:
        await message.answer("Ticket not found.")
        return
    try:
        await bot.delete_forum_topic(chat_id=thread.chat_id, message_thread_id=thread.message_thread_id)
        new_topic = await bot.create_forum_topic(
            chat_id=thread.chat_id, name=f"🧹 {ticket.public_ref} · {ticket.subject[:45]}"
        )
        thread.message_thread_id = new_topic.message_thread_id
        await session.flush()
        await bot.send_message(
            chat_id=thread.chat_id, message_thread_id=thread.message_thread_id,
            text=f"🧹 Chat history cleared by admin.\n🎫 <b>{ticket.public_ref}</b> — {ticket.subject}\nStatus: <b>{ticket.status.value}</b>",
            reply_markup=_ticket_action_keyboard(ticket), parse_mode="HTML",
        )
    except Exception as exc:  # noqa: BLE001
        await message.answer(
            f"Could not clear this topic. Make sure the bot is an administrator with Manage Topics permission. ({str(exc)[:180]})"
        )


# ───────────────────────────────────────────────────────────── live staff chat
@router.message(F.message_thread_id)
async def on_staff_topic_message(message: Message, session: AsyncSession, bot: Bot) -> None:
    if message.chat.type != "supergroup" or message.from_user is None or message.from_user.is_bot:
        return
    thread = await bot_services.get_thread_ticket(session, message.chat.id, message.message_thread_id)
    if thread is None:
        return
    tg = message.from_user
    if await bot_services.is_staff(session, tg.id) is None:
        return
    ticket = await tickets_service.get_ticket(session, thread.ticket_id)
    if ticket is None:
        return
    if ticket.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await message.reply("This ticket is closed. Press Reopen on the ticket controls before replying.")
        return
    user = await users_service.get_user(session, ticket.user_id)
    if user is None or user.is_blocked_bot:
        await message.reply("The customer cannot currently receive bot messages.")
        return

    content = message.text or message.caption or "[attachment]"
    if message.photo:
        content_type = ContentType.PHOTO
    elif message.document:
        content_type = ContentType.DOCUMENT
    elif message.voice:
        content_type = ContentType.VOICE
    elif message.video:
        content_type = ContentType.VIDEO
    elif message.sticker:
        content_type = ContentType.STICKER
    elif message.audio:
        content_type = ContentType.OTHER
    else:
        content_type = ContentType.TEXT

    agent = await agents_service.get_agent_by_telegram_id(session, tg.id)
    if (
        not settings.is_admin(tg.id)
        and (agent is None or ticket.assigned_agent_id != agent.id)
    ):
        await message.reply("This ticket is assigned to another agent. Only its owner or an admin can reply.")
        return
    outbound_record = await tickets_service.add_message(
        session, ticket, direction=MessageDirection.OUTBOUND,
        sender_type=SenderType.AGENT if agent else SenderType.ADMIN,
        content=content, content_type=content_type,
        user_id=user.id,
        agent_id=agent.id if agent else None,
        extra={"staff_chat_id": message.chat.id, "staff_message_id": message.message_id},
    )
    if ticket.status in {TicketStatus.OPEN, TicketStatus.PENDING, TicketStatus.ASSIGNED}:
        await tickets_service.set_waiting_customer(session, ticket)
    try:
        delivered = await bot.copy_message(
            chat_id=user.telegram_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
        )
        # Save the message ID as it appears in the customer's private chat.
        # A later Telegram reply to that message can then be routed back to
        # this exact ticket, even when the customer has several open tickets.
        outbound_record.telegram_message_id = delivered.message_id
        await session.flush()
    except Exception as exc:  # noqa: BLE001
        await message.reply(f"Could not deliver the reply to the customer: {str(exc)[:160]}")



__all__ = ["router"]
