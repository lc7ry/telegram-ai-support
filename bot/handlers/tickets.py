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
from backend.services import audit as audit_service
from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import (
    cancel_menu,
    csat_keyboard,
    faq_keyboard,
    main_menu,
    tickets_keyboard,
)
from bot.states import CheckStatus, CustomerFeedbackState
from config.settings import settings
from database.models import (
    ContentType,
    CustomerFeedback,
    KnowledgeBaseEntry,
    Ticket,
    TicketStatus,
    User,
)

router = Router(name="tickets")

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


async def _latest_ticket_is_closed(session: AsyncSession, user: User) -> bool:
    recent = await tickets_service.get_user_tickets(
        session, user.id, active_only=False, limit=1
    )
    return bool(recent and recent[0].status in CLOSED_STATUSES)


# ───────────────────────────────────────────────────────── my tickets
@router.message(Command("mytickets"))
@router.message(F.text.in_(variants("btn_my_tickets")), StateFilter(None))
async def my_tickets(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str
) -> None:
    await state.clear()
    # تەنها تیکێتە چالاکەکان پیشان بدە؛ تیکێتی داخراو لە لیستی کڕیار لادەبرێت.
    tickets = await tickets_service.get_user_tickets(
        session, user.id, active_only=True, limit=10
    )
    if not tickets:
        await message.answer(t("my_tickets_empty", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))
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
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


@router.message(CheckStatus.waiting, F.text)
async def check_status_process(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str
) -> None:
    ref = (message.text or "").strip()
    await state.clear()
    ticket = await tickets_service.get_ticket_by_ref(session, ref)
    if ticket is None or ticket.user_id != user.id:
        await message.answer(
            t("check_status_not_found", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id)))
        )
        return
    await message.answer(_fmt_ticket(ticket, lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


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
        await message.answer(t("faq_empty", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))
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
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, user: User, lang: str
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
    await state.update_data(feedback_ticket_id=ticket.id)
    await state.set_state(CustomerFeedbackState.waiting_comment)
    if callback.message is not None:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:  # noqa: BLE001 - old Telegram message may no longer be editable
            pass
        await callback.message.answer(t("csat_thanks", lang, rating=rating))
        await callback.message.answer(t("csat_comment_prompt", lang))
    await callback.answer()


@router.message(CustomerFeedbackState.waiting_comment, Command("skip"))
async def skip_feedback_comment(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("csat_comment_skipped", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


@router.message(CustomerFeedbackState.waiting_comment, F.text)
async def save_feedback_comment(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str
) -> None:
    data = await state.get_data()
    ticket_id = data.get("feedback_ticket_id")
    comment = (message.text or "").strip()
    await state.clear()
    if not ticket_id or not comment:
        await message.answer(t("csat_comment_skipped", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))
        return
    ticket = await tickets_service.get_ticket(session, int(ticket_id))
    if ticket is None or ticket.user_id != user.id:
        await message.answer(t("csat_comment_skipped", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))
        return
    feedback = await session.scalar(
        select(CustomerFeedback).where(CustomerFeedback.ticket_id == ticket.id)
    )
    if feedback is None:
        await message.answer(t("csat_comment_skipped", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))
        return
    feedback.comment = comment[:2000]
    await session.flush()
    await message.answer(t("csat_comment_saved", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


# ───────────────────────────────────────────────────────── attachments

# ───────────────────────────────────────────── private customer message audit
def _message_audit_metadata(message: Message, user: User, content: str, kind: str) -> dict:
    """Store customer message content and context for administrator review only."""
    sender = message.from_user
    return {
        "telegram_user_id": sender.id if sender else user.telegram_id,
        "username": sender.username if sender else user.username,
        "display_name": user.display_name,
        "chat_id": message.chat.id,
        "message_id": message.message_id,
        "content_type": kind,
        "content": content[:3500],
        "caption": (message.caption or "")[:1000],
    }


@router.message(F.photo | F.document | F.voice | F.video | F.audio | F.sticker | F.animation)
async def on_media_audit(message: Message, session: AsyncSession, user: User, bot: Bot) -> None:
    """Record attachments and captions; never create or forward a normal ticket."""
    if message.photo:
        kind, detail = "photo", "[Photo]"
    elif message.document:
        kind, detail = "document", f"[Document: {(message.document.file_name or 'unnamed')}]"
    elif message.voice:
        kind, detail = "voice", "[Voice message]"
    elif message.video:
        kind, detail = "video", "[Video]"
    elif message.audio:
        kind, detail = "audio", "[Audio]"
    elif message.animation:
        kind, detail = "animation", "[Animation]"
    else:
        kind, detail = "sticker", "[Sticker]"
    content = message.caption or detail
    # Continue an already-open urgent conversation in its existing private ticket thread.
    active = await tickets_service.get_user_tickets(session, user.id, active_only=True, limit=1)
    if active and active[0].is_urgent:
        file_id = (
            message.photo[-1].file_id if message.photo else
            message.document.file_id if message.document else
            message.voice.file_id if message.voice else
            message.video.file_id if message.video else
            message.audio.file_id if message.audio else
            message.animation.file_id if message.animation else
            message.sticker.file_id if message.sticker else None
        )
        content_type = {
            "photo": ContentType.PHOTO, "document": ContentType.DOCUMENT,
            "voice": ContentType.VOICE, "video": ContentType.VIDEO,
            "audio": ContentType.OTHER, "animation": ContentType.OTHER,
            "sticker": ContentType.STICKER,
        }[kind]
        delivered = await bot_services.forward_customer_message(
            bot, session, active[0], user, message,
            content=content, content_type=content_type, file_id=file_id,
        )
        if delivered:
            return
    await audit_service.log_action(
        session, action="customer.attachment", actor_type="user",
        actor_id=message.from_user.id if message.from_user else user.telegram_id,
        entity_type="telegram_message", entity_id=message.message_id,
        extra=_message_audit_metadata(message, user, content, kind),
    )
    await message.answer(t("audit_message_received", user.language), reply_markup=main_menu(user.language, is_admin=settings.is_admin(user.telegram_id)))


@router.message(StateFilter(None), F.text)
async def on_free_text_audit(message: Message, session: AsyncSession, user: User, bot: Bot) -> None:
    """Record ordinary customer text privately; no AI answer or group notification."""
    content = (message.text or "").strip()
    if not content or content.startswith("/"):
        return
    active = await tickets_service.get_user_tickets(session, user.id, active_only=True, limit=1)
    if active and active[0].is_urgent:
        delivered = await bot_services.forward_customer_message(
            bot, session, active[0], user, message,
            content=content, content_type=ContentType.TEXT,
        )
        if delivered:
            return
    await audit_service.log_action(
        session, action="customer.message", actor_type="user",
        actor_id=message.from_user.id if message.from_user else user.telegram_id,
        entity_type="telegram_message", entity_id=message.message_id,
        extra=_message_audit_metadata(message, user, content, "text"),
    )
    await message.answer(t("audit_message_received", user.language), reply_markup=main_menu(user.language, is_admin=settings.is_admin(user.telegram_id)))


__all__ = ["router"]
