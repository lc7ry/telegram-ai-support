"""Customer handlers: My Tickets, Check Status, FAQ, CSAT and media intake."""
from __future__ import annotations

from typing import Optional, Tuple

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services import tickets as tickets_service
from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import (
    cancel_menu,
    csat_keyboard,
    faq_keyboard,
    main_menu,
    tickets_keyboard,
)
from bot.states import CheckStatus
from config.settings import settings
from database.models import (
    ContentType,
    CustomerFeedback,
    KnowledgeBaseEntry,
    Message as TicketMessage,
    MessageDirection,
    Ticket,
    TicketStatus,
    User,
)

router = Router(name="tickets")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")

CLOSED_STATUSES = {TicketStatus.RESOLVED, TicketStatus.CLOSED}


def _status_value(ticket: Ticket) -> str:
    status = ticket.status
    return status.value if hasattr(status, "value") else str(status)


def _fmt_ticket(ticket: Ticket, lang: str) -> str:
    updated = ticket.updated_at.strftime("%Y-%m-%d %H:%M") if ticket.updated_at else "-"
    return t(
        "ticket_summary",
        lang,
        ref=ticket.public_ref,
        subject=ticket.subject,
        status=t(f"status_{_status_value(ticket)}", lang),
        priority=ticket.priority.value,
        updated=updated,
    )


# ───────────────────────────────────────────────────────── my tickets
@router.message(Command("mytickets"))
@router.message(F.text.in_(variants("btn_my_tickets")), StateFilter(None))
async def my_tickets(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str
) -> None:
    await state.clear()
    tickets = await tickets_service.get_user_tickets(
        session, user.id, active_only=False, limit=10
    )
    if not tickets:
        await message.answer(t("my_tickets_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(
        t("my_tickets_title", lang), reply_markup=tickets_keyboard(tickets, lang)
    )


@router.callback_query(F.data.startswith("ticket:"))
async def on_ticket(
    callback: CallbackQuery, session: AsyncSession, user: User, lang: str
) -> None:
    try:
        ticket_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return

    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None or ticket.user_id != user.id:
        await callback.answer(t("check_status_not_found", lang), show_alert=True)
        return

    await callback.answer()
    if callback.message is not None:
        await callback.message.answer(_fmt_ticket(ticket, lang))
        if ticket.status in CLOSED_STATUSES:
            existing = await session.scalar(
                select(CustomerFeedback.id).where(CustomerFeedback.ticket_id == ticket.id)
            )
            if existing is None:
                await callback.message.answer(
                    t("csat_intro", lang, ref=ticket.public_ref),
                    reply_markup=csat_keyboard(ticket.id),
                )


# ───────────────────────────────────────────────────────── check status
@router.message(Command("status"))
@router.message(F.text.in_(variants("btn_status")), StateFilter(None))
async def check_status_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(CheckStatus.waiting)
    await message.answer(t("check_status_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(CheckStatus.waiting, F.text.in_(variants("btn_cancel")))
async def check_status_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(CheckStatus.waiting, F.text)
async def check_status_process(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str
) -> None:
    ref = (message.text or "").strip()
    await state.clear()
    ticket = await tickets_service.get_ticket_by_ref(session, ref)
    if ticket is None or ticket.user_id != user.id:
        await message.answer(
            t("check_status_not_found", lang), reply_markup=main_menu(lang)
        )
        return
    await message.answer(_fmt_ticket(ticket, lang), reply_markup=main_menu(lang))


# ───────────────────────────────────────────────────────── faq
@router.message(Command("faq"))
@router.message(F.text.in_(variants("btn_faq")), StateFilter(None))
async def faq_list(message: Message, session: AsyncSession, lang: str) -> None:
    entries = (
        await session.scalars(
            select(KnowledgeBaseEntry)
            .where(KnowledgeBaseEntry.is_active.is_(True))
            .order_by(KnowledgeBaseEntry.weight.desc(), KnowledgeBaseEntry.id.asc())
            .limit(20)
        )
    ).all()
    if not entries:
        await message.answer(t("faq_empty", lang), reply_markup=main_menu(lang))
        return
    await message.answer(t("faq_title", lang), reply_markup=faq_keyboard(entries, lang))


@router.callback_query(F.data.startswith("faq:"))
async def on_faq(callback: CallbackQuery, session: AsyncSession, lang: str) -> None:
    try:
        entry_id = int((callback.data or "").split(":", 1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return

    entry = await session.get(KnowledgeBaseEntry, entry_id)
    if entry is None or not entry.is_active:
        await callback.answer(t("faq_empty", lang), show_alert=True)
        return

    await callback.answer()
    if callback.message is not None:
        await callback.message.answer(f"❓ {entry.question}\n\n💡 {entry.answer}")


# ───────────────────────────────────────────────────────── csat
@router.callback_query(F.data.startswith("csat:"))
async def on_csat(
    callback: CallbackQuery, session: AsyncSession, user: User, lang: str
) -> None:
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        await callback.answer()
        return
    try:
        ticket_id, rating = int(parts[1]), int(parts[2])
    except ValueError:
        await callback.answer()
        return

    ticket = await tickets_service.get_ticket(session, ticket_id)
    if ticket is None or ticket.user_id != user.id:
        await callback.answer()
        return

    await tickets_service.add_feedback(session, ticket, user_id=user.id, rating=rating)
    await session.flush()
    try:
        if callback.message is not None:
            await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001 - message may be too old to edit
        pass
    await callback.answer(t("csat_thanks", lang, rating=rating))


# ───────────────────────────────────────────────────────── attachments
def _extract_media(message: Message) -> Tuple[ContentType, Optional[str], str]:
    if message.photo:
        return ContentType.PHOTO, message.photo[-1].file_id, message.caption or "[photo]"
    if message.document:
        name = message.document.file_name or "[document]"
        return ContentType.DOCUMENT, message.document.file_id, message.caption or name
    if message.voice:
        return ContentType.VOICE, message.voice.file_id, message.caption or "[voice message]"
    if message.video:
        return ContentType.VIDEO, message.video.file_id, message.caption or "[video]"
    if message.audio:
        return ContentType.OTHER, message.audio.file_id, message.caption or "[audio]"
    if message.sticker:
        return ContentType.STICKER, message.sticker.file_id, "[sticker]"
    return ContentType.OTHER, None, "[attachment]"


@router.message(StateFilter(None), F.photo | F.document | F.voice | F.video | F.audio | F.sticker)
async def on_media(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
    within_hours: bool = True,
) -> None:
    await state.clear()
    content_type, file_id, label = _extract_media(message)

    active = await tickets_service.get_user_tickets(
        session, user.id, active_only=True, limit=1
    )
    if active:
        ticket = active[0]
        delivered = await bot_services.forward_customer_message(
            bot, session, ticket, user, message,
            content=label, content_type=content_type, file_id=file_id,
        )
    else:
        classification = await bot_services.classify_message(label, lang)
        ticket = await bot_services.open_ticket(
            session, user,
            subject=bot_services.short_subject(label, "Attachment"),
            text=label, classification=classification,
            content_type=content_type, file_id=file_id,
        )
        await bot_services.notify_admins_new_ticket(session, ticket, user)
        group_id = settings.urgent_group_id if ticket.is_urgent else settings.support_group_id
        delivered = await bot_services.post_ticket_to_group(
            bot, session, ticket, user, group_id, label
        )

    await message.answer(
        t("media_received", lang, ref=ticket.public_ref), reply_markup=main_menu(lang)
    )
    if not delivered:
        await message.answer(t("ticket_delivery_warning", lang, ref=ticket.public_ref))


@router.message(StateFilter(None), F.text)
async def on_free_text(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
    within_hours: bool = True,
) -> None:
    text = (message.text or "").strip()
    if not text:
        return
    if text.startswith("/"):
        await message.answer(t("help", lang), reply_markup=main_menu(lang))
        return
    # If the customer is replying to a staff message copied by the bot,
    # resolve that exact outbound message to its ticket. This supports several
    # simultaneously-open tickets without mixing their conversations.
    ticket = None
    if message.reply_to_message is not None:
        outbound = await session.scalar(
            select(TicketMessage)
            .join(Ticket, Ticket.id == TicketMessage.ticket_id)
            .where(
                Ticket.user_id == user.id,
                TicketMessage.direction == MessageDirection.OUTBOUND,
                TicketMessage.telegram_message_id == message.reply_to_message.message_id,
            )
            .order_by(TicketMessage.created_at.desc())
        )
        if outbound is not None:
            ticket = await tickets_service.get_ticket(session, outbound.ticket_id)

    # For a normal message (not a Telegram reply), continue the customer's
    # most recently active ticket instead of accidentally opening a new one.
    if ticket is None:
        active_tickets = await tickets_service.get_user_tickets(
            session, user.id, active_only=True, limit=20
        )
        if active_tickets:
            # Prefer the ticket that most recently received an agent reply.
            # This keeps a continuing conversation attached to the same ticket
            # even when the customer has several tickets open at once.
            ticket = max(
                active_tickets,
                key=lambda item: (
                    item.last_agent_message_at
                    or item.updated_at
                    or item.created_at
                ),
            )

    if ticket is not None:
        if ticket.status in CLOSED_STATUSES:
            await message.answer(
                t("check_status_not_found", lang),
                reply_markup=main_menu(lang),
            )
            return
        delivered = await bot_services.forward_customer_message(
            bot, session, ticket, user, message,
            content=text, content_type=ContentType.TEXT,
        )
        await message.answer(
            t("followup_received", lang, ref=ticket.public_ref),
            reply_markup=main_menu(lang),
        )
        if not delivered:
            await message.answer(
                t("ticket_delivery_warning", lang, ref=ticket.public_ref)
            )
        return

    await bot_services.handle_question(
        bot, message, session, user, lang, text, within_hours=within_hours
    )


__all__ = ["router"]
