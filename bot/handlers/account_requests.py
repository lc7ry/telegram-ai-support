"""Customer intake for trading-account creation and deposits."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import cancel_menu, main_menu
from bot.states import AccountRequest
from config.settings import settings
from database.models import User

router = Router(name="account_requests")


async def _start_request(message: Message, state: FSMContext, lang: str, kind: str) -> None:
    if not settings.account_deposit_group_id:
        await message.answer(t("account_group_unavailable", lang))
        return
    await state.clear()
    await state.update_data(account_request_kind=kind)
    await state.set_state(AccountRequest.subject)
    await message.answer(t("account_subject_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(F.text.in_(variants("btn_deposit")), StateFilter(None))
async def deposit_start(message: Message, state: FSMContext, lang: str) -> None:
    await _start_request(message, state, lang, "deposit")


@router.message(F.text.in_(variants("btn_new_account")), StateFilter(None))
async def new_account_start(message: Message, state: FSMContext, lang: str) -> None:
    await _start_request(message, state, lang, "new_account")


@router.message(AccountRequest.subject, F.text)
async def account_request_subject(message: Message, state: FSMContext, lang: str) -> None:
    subject = " ".join((message.text or "").split())
    if not subject:
        await message.answer(t("subject_empty", lang))
        return
    await state.update_data(account_request_subject=subject[:220])
    await state.set_state(AccountRequest.details)
    await message.answer(t("account_details_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.details, F.text)
async def account_request_details(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
) -> None:
    details = (message.text or "").strip()
    if not details:
        await message.answer(t("account_details_prompt", lang))
        return

    data = await state.get_data()
    kind = data.get("account_request_kind", "deposit")
    kind_label = "Deposit" if kind == "deposit" else "New Account"
    localized_kind = t("account_kind_deposit" if kind == "deposit" else "account_kind_new_account", lang)
    subject = (data.get("account_request_subject") or kind_label)[:220]
    ticket_subject = f"[{kind_label}] {subject}"[:255]
    ticket_text = f"Request type: {kind_label}\n\n{details}"
    await state.clear()

    ticket = await bot_services.open_ticket(
        session,
        user,
        subject=ticket_subject,
        text=ticket_text,
        urgency_reason=f"Customer requested {kind_label.lower()} assistance",
    )
    try:
        await bot_services.notify_admins_new_ticket(session, ticket, user)
    except Exception:
        # Notification failures must not discard an already-created customer ticket.
        import logging
        logging.getLogger(__name__).exception("Could not queue admin notification for %s", ticket.public_ref)

    delivered = await bot_services.post_ticket_to_group(
        bot,
        session,
        ticket,
        user,
        settings.account_deposit_group_id,
        ticket_text,
    )
    await message.answer(
        t("account_ticket_received", lang, kind=localized_kind, ref=ticket.public_ref),
        reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))),
    )
    if not delivered:
        await message.answer(t("ticket_delivery_warning", lang, ref=ticket.public_ref))


__all__ = ["router"]
