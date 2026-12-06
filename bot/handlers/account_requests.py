"""Customer Support submenu and account/deposit request intake."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import cancel_menu, customer_support_menu, main_menu
from bot.states import AccountRequest
from config.settings import settings
from database.models import User

logger = logging.getLogger(__name__)
router = Router(name="account_requests")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


@router.message(F.text.in_(variants("btn_customer_support")), StateFilter(None))
async def customer_support_start(message: Message, lang: str) -> None:
    """Open the Customers submenu."""
    await message.answer(
        t("customer_support_menu_title", lang),
        reply_markup=customer_support_menu(lang),
    )


@router.message(F.text.in_(variants("btn_deposit")), StateFilter(None))
@router.message(F.text.in_(variants("btn_new_account")), StateFilter(None))
async def account_option_start(message: Message, state: FSMContext, lang: str) -> None:
    """Start a guided account or deposit request."""
    selected = (message.text or "").strip()
    kind = "deposit" if selected in variants("btn_deposit") else "new_account"
    await state.update_data(account_request_kind=kind)
    await state.set_state(AccountRequest.subject)
    await message.answer(t("account_subject_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.subject, F.text.in_(variants("btn_cancel")))
@router.message(AccountRequest.details, F.text.in_(variants("btn_cancel")))
async def account_request_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=customer_support_menu(lang))


@router.message(AccountRequest.subject, F.text)
async def account_request_subject(message: Message, state: FSMContext, lang: str) -> None:
    subject = " ".join((message.text or "").split())[:100]
    if not subject:
        await message.answer(t("account_subject_prompt", lang))
        return
    await state.update_data(account_request_subject=subject)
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
    kind = data.get("account_request_kind", "new_account")
    subject = data.get("account_request_subject", "Customer request")
    ticket = await bot_services.open_ticket(
        session,
        user,
        subject=f"{kind.replace('_', ' ').title()}: {subject}",
        text=details,
    )
    await state.clear()

    group_notified = False
    if settings.account_deposit_group_id:
        username = f"@{message.from_user.username}" if message.from_user and message.from_user.username else "Not provided"
        group_text = (
            f"📥 CUSTOMER {kind.replace('_', ' ').upper()} REQUEST\n"
            f"Ticket: {ticket.public_ref}\n"
            f"Customer: {user.display_name}\n"
            f"Telegram: {username}\n"
            f"Telegram ID: {user.telegram_id}\n"
            f"Language: {user.language or 'en'}\n"
            f"Subject: {subject}\n\n"
            f"Details:\n{details}"
        )
        try:
            await bot.send_message(settings.account_deposit_group_id, group_text)
            group_notified = True
        except Exception:
            logger.exception("Could not forward account/deposit request %s", ticket.public_ref)

    kind_label = t("account_kind_deposit" if kind == "deposit" else "account_kind_new_account", lang)
    await message.answer(
        t("account_ticket_received", lang, kind=kind_label, ref=ticket.public_ref),
        reply_markup=customer_support_menu(lang),
    )
    if not group_notified:
        await message.answer(
            t("account_delivery_warning", lang, ref=ticket.public_ref),
            reply_markup=customer_support_menu(lang),
        )


@router.message(F.text.in_(variants("btn_back")), StateFilter(None))
async def customer_support_back(message: Message, lang: str) -> None:
    """Return from the Customers submenu to the main menu."""
    await message.answer(t("menu_title", lang), reply_markup=main_menu(lang))


__all__ = ["router"]
