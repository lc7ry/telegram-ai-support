"""Staff handlers: the 13 Telegram admin commands and urgent take-ownership.

Commands: /admin /stats /tickets /urgent /assign /reply /close /reopen
          /ban /unban /broadcast /agents /help (customer help lives in start).
Every handler is gated by :class:`IsAgent` (any support staff) or
:class:`IsAdmin` (owners/admins only) and records an audit entry.
"""
from __future__ import annotations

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
)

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
@router.callback_query(F.data.startswith("own:"), IsAgent())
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
        await callback.answer("Ticket not found", show_alert=True)
        return

    tg = callback.from_user
    name = tg.full_name or (f"@{tg.username}" if tg.username else str(tg.id))
    agent = await agents_service.get_or_create_agent(
        session, tg.id, name, username=tg.username
    )
    await tickets_service.assign_ticket(
        session, ticket, agent_id=agent.id, note="Taken via urgent alert"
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
    await bot_services.send_audit_log(
        callback.bot, action="ticket.take", actor_type="agent", actor_id=tg.id,
        entity_type="ticket", entity_id=ticket.id, extra={"agent_id": agent.id},
    )
    await callback.answer(t("owner_taken", "en", agent=agent.name))
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001
        pass
    await bot_services.alert_group(bot, f"🙋 {agent.name} took ownership of {ticket.public_ref}")


__all__ = ["router"]
