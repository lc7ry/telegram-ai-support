"""Customer intake for trading-account opening and deposit requests."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import cancel_menu, customer_support_menu, main_menu, urgent_forward_keyboard
from bot.states import AccountRequest
from config.settings import settings
from database.models import User

router = Router(name="account_requests")
logger = logging.getLogger(__name__)


@router.message(F.text.in_(variants("btn_customer_support")), StateFilter(None))
async def customer_support_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("customer_support_menu_title", lang), reply_markup=customer_support_menu(lang))


@router.message(F.text.in_(variants("btn_deposit")), StateFilter(None))
async def deposit_start(message: Message, state: FSMContext, lang: str) -> None:
    await _begin(message, state, lang, "deposit")


@router.message(F.text.in_(variants("btn_new_account")), StateFilter(None))
async def new_account_start(message: Message, state: FSMContext, lang: str) -> None:
    await _begin(message, state, lang, "new_account")


async def _begin(message: Message, state: FSMContext, lang: str, kind: str) -> None:
    await state.clear()
    await state.update_data(account_request_kind=kind)
    await state.set_state(AccountRequest.subject)
    await message.answer(t("account_subject_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.subject, F.text.in_(variants("btn_cancel")))
@router.message(AccountRequest.details, F.text.in_(variants("btn_cancel")))
async def cancel_account_request(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(AccountRequest.subject, F.text)
async def account_subject(message: Message, state: FSMContext, lang: str) -> None:
    subject = " ".join((message.text or "").split())
    if not subject:
        await message.answer(t("account_subject_prompt", lang), reply_markup=cancel_menu(lang))
        return
    await state.update_data(account_request_subject=subject[:180])
    await state.set_state(AccountRequest.details)
    await message.answer(t("account_details_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.details, F.text)
async def account_details(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
) -> None:
    details = (message.text or "").strip()
    if not details:
        await message.answer(t("account_details_prompt", lang), reply_markup=cancel_menu(lang))
        return

    data = await state.get_data()
    kind = data.get("account_request_kind", "deposit")
    is_deposit = kind == "deposit"
    label = "Deposit" if is_deposit else "New Account"
    localized_kind = t("account_kind_deposit" if is_deposit else "account_kind_new_account", lang)
    subject = (data.get("account_request_subject") or label)[:180]
    ticket_subject = f"[{label}] {subject}"[:255]
    ticket_body = f"Request type: {label}\n\n{details}"

    # Create the ticket before attempting Telegram delivery so a temporary
    # group outage never loses the customer's request.
    ticket = await bot_services.open_ticket(
        session,
        user,
        subject=ticket_subject,
        text=ticket_body,
    )
    await state.clear()

    delivered = False
    try:
        group_text = (
            f"📩 {label.upper()} REQUEST\n"
            f"Ticket: {ticket.public_ref}\n"
            f"Customer: {user.display_name} (ID: {user.telegram_id})\n"
            f"Username: @{user.username}" if user.username else
            f"📩 {label.upper()} REQUEST\nTicket: {ticket.public_ref}\nCustomer: {user.display_name} (ID: {user.telegram_id})"
        )
        group_text += f"\nSubject: {ticket_subject}\n\n{ticket_body}"
        await bot.send_message(
            settings.account_deposit_group_id,
            group_text,
            reply_markup=urgent_forward_keyboard(ticket.id, "en"),
        )
        delivered = True
    except Exception:
        logger.exception("Could not deliver account/deposit ticket %s to its group", ticket.public_ref)

    try:
        await bot_services.notify_admins_new_ticket(session, ticket, user)
    except Exception:
        logger.exception("Could not queue admin notification for account/deposit ticket %s", ticket.public_ref)

    await message.answer(
        t("account_ticket_received", lang, kind=localized_kind, ref=ticket.public_ref),
        reply_markup=main_menu(lang),
    )
    if not delivered:
        await message.answer(t("account_delivery_warning", lang, ref=ticket.public_ref))


__all__ = ["router"]
