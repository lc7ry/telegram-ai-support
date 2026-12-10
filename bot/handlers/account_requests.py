"""Customer account and FIB deposit request intake."""
from __future__ import annotations

import logging
import re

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

FIB_NUMBER = "774 119 2107"


def _is_image(message: Message) -> bool:
    return bool(message.photo) or bool(
        message.document and (message.document.mime_type or "").startswith("image/")
    )


def _media_message_id(message: Message) -> int | None:
    if message.photo:
        return message.photo[-1].file_id and message.message_id
    if message.document and (message.document.mime_type or "").startswith("image/"):
        return message.message_id
    return None


async def _ask_image(message: Message, lang: str, prompt_key: str) -> None:
    await message.answer(t(prompt_key, lang), reply_markup=cancel_menu(lang))


async def _finish_request(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
    *,
    kind: str,
    subject: str,
    details: str,
    media_ids: list[int],
) -> None:
    ticket = await bot_services.open_ticket(
        session, user, subject=f"{kind.replace('_', ' ').title()}: {subject}", text=details
    )
    group_notified = False
    group_id = settings.account_deposit_group_id
    if group_id:
        username = f"@{message.from_user.username}" if message.from_user and message.from_user.username else "Not provided"
        group_text = (
            f"📥 CUSTOMER {kind.replace('_', ' ').upper()} REQUEST\n"
            f"Ticket: {ticket.public_ref}\n"
            f"Customer: {user.display_name}\n"
            f"Telegram: {username}\n"
            f"Telegram ID: {user.telegram_id}\n"
            f"Language: {user.language or 'en'}\n\n{details}"
        )
        try:
            await bot.send_message(group_id, group_text)
            for media_id in media_ids:
                await bot.copy_message(
                    chat_id=group_id, from_chat_id=message.chat.id, message_id=media_id
                )
            group_notified = True
        except Exception:
            logger.exception("Could not forward account/deposit request %s", ticket.public_ref)

    await state.clear()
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


@router.message(F.text.in_(variants("btn_customer_support")), StateFilter(None))
async def customer_support_start(message: Message, lang: str) -> None:
    await message.answer(
        t("customer_support_menu_title", lang),
        reply_markup=customer_support_menu(lang),
    )


@router.message(F.text.in_(variants("btn_deposit")), StateFilter(None))
@router.message(F.text.in_(variants("btn_new_account")), StateFilter(None))
async def account_option_start(message: Message, state: FSMContext, lang: str) -> None:
    selected = (message.text or "").strip()
    kind = "deposit" if selected in variants("btn_deposit") else "new_account"
    await state.clear()
    await state.update_data(account_request_kind=kind, media_ids=[])
    if kind == "deposit":
        await state.set_state(AccountRequest.deposit_amount)
        await message.answer(t("deposit_start", lang, fib=FIB_NUMBER), reply_markup=cancel_menu(lang))
    else:
        await state.set_state(AccountRequest.full_name)
        await message.answer(t("new_account_full_name", lang), reply_markup=cancel_menu(lang))


@router.message(StateFilter(*AccountRequest.__all_states__), F.text.in_(variants("btn_cancel")))
async def account_request_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=customer_support_menu(lang))


# ── New account: every field and every requested image is mandatory.
@router.message(AccountRequest.full_name, F.text)
async def new_account_name(message: Message, state: FSMContext, lang: str) -> None:
    value = " ".join((message.text or "").split())[:150]
    if not value:
        await message.answer(t("new_account_full_name", lang))
        return
    await state.update_data(full_name=value)
    await state.set_state(AccountRequest.phone)
    await message.answer(t("new_account_phone", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.phone, F.text)
async def new_account_phone(message: Message, state: FSMContext, lang: str) -> None:
    value = " ".join((message.text or "").split())[:40]
    if len(re.sub(r"\D", "", value)) < 7:
        await message.answer(t("new_account_phone", lang))
        return
    await state.update_data(phone=value)
    await state.set_state(AccountRequest.email)
    await message.answer(t("new_account_email", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.email, F.text)
async def new_account_email(message: Message, state: FSMContext, lang: str) -> None:
    value = (message.text or "").strip()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        await message.answer(t("new_account_email_invalid", lang))
        return
    await state.update_data(email=value)
    await state.set_state(AccountRequest.passport)
    await _ask_image(message, lang, "new_account_passport")


@router.message(AccountRequest.passport)
async def new_account_passport(message: Message, state: FSMContext, lang: str) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "new_account_passport")
        return
    data = await state.get_data()
    await state.update_data(media_ids=data.get("media_ids", []) + [message.message_id])
    await state.set_state(AccountRequest.national_id_front)
    await _ask_image(message, lang, "new_account_id_front")


@router.message(AccountRequest.national_id_front)
async def new_account_id_front(message: Message, state: FSMContext, lang: str) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "new_account_id_front")
        return
    data = await state.get_data()
    await state.update_data(media_ids=data.get("media_ids", []) + [message.message_id])
    await state.set_state(AccountRequest.national_id_back)
    await _ask_image(message, lang, "new_account_id_back")


@router.message(AccountRequest.national_id_back)
async def new_account_id_back(message: Message, state: FSMContext, lang: str) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "new_account_id_back")
        return
    data = await state.get_data()
    await state.update_data(media_ids=data.get("media_ids", []) + [message.message_id])
    await state.set_state(AccountRequest.info_card_front)
    await _ask_image(message, lang, "new_account_info_front")


@router.message(AccountRequest.info_card_front)
async def new_account_info_front(message: Message, state: FSMContext, lang: str) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "new_account_info_front")
        return
    data = await state.get_data()
    await state.update_data(media_ids=data.get("media_ids", []) + [message.message_id])
    await state.set_state(AccountRequest.info_card_back)
    await _ask_image(message, lang, "new_account_info_back")


@router.message(AccountRequest.info_card_back)
async def new_account_info_back(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str, bot: Bot
) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "new_account_info_back")
        return
    data = await state.get_data()
    media_ids = data.get("media_ids", []) + [message.message_id]
    details = (
        f"Full name: {data['full_name']}\nPhone: {data['phone']}\nEmail: {data['email']}\n"
        "Documents attached: passport, national ID (front and back), information card (front and back)."
    )
    await _finish_request(
        message, state, session, user, lang, bot, kind="new_account",
        subject=data["full_name"], details=details, media_ids=media_ids,
    )


# ── Deposit: payment proof and trading account number are both required.
@router.message(AccountRequest.deposit_amount, F.text)
async def deposit_amount(message: Message, state: FSMContext, lang: str) -> None:
    value = " ".join((message.text or "").split())[:60]
    if not value or not re.search(r"\d", value):
        await message.answer(t("deposit_amount_prompt", lang))
        return
    await state.update_data(deposit_amount=value)
    await state.set_state(AccountRequest.deposit_confirmation)
    await message.answer(t("deposit_confirmation", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.deposit_confirmation, F.text)
async def deposit_confirmation(message: Message, state: FSMContext, lang: str) -> None:
    value = (message.text or "").strip().lower()
    if value in {"yes", "y", "نعم", "بەڵێ"}:
        await state.set_state(AccountRequest.deposit_proof)
        await _ask_image(message, lang, "deposit_proof_prompt")
    elif value in {"no", "n", "لا", "نەخێر"}:
        await state.clear()
        await message.answer(t("deposit_not_made", lang), reply_markup=customer_support_menu(lang))
    else:
        await message.answer(t("deposit_confirmation", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.deposit_proof)
async def deposit_proof(message: Message, state: FSMContext, lang: str) -> None:
    if not _is_image(message):
        await _ask_image(message, lang, "deposit_proof_prompt")
        return
    await state.update_data(deposit_proof_id=message.message_id)
    await state.set_state(AccountRequest.trading_account)
    await message.answer(t("deposit_trading_account", lang), reply_markup=cancel_menu(lang))


@router.message(AccountRequest.trading_account, F.text)
async def deposit_trading_account(
    message: Message, state: FSMContext, session: AsyncSession, user: User, lang: str, bot: Bot
) -> None:
    account_number = " ".join((message.text or "").split())[:80]
    if not account_number:
        await message.answer(t("deposit_trading_account", lang))
        return
    data = await state.get_data()
    details = (
        f"Deposit amount: {data['deposit_amount']}\n"
        f"FIB transfer destination: {FIB_NUMBER}\n"
        f"Trading account number: {account_number}\n"
        "Customer confirmed the transfer and attached proof."
    )
    await _finish_request(
        message, state, session, user, lang, bot, kind="deposit",
        subject=f"Deposit {data['deposit_amount']}", details=details,
        media_ids=[data["deposit_proof_id"]],
    )


@router.message(F.text.in_(variants("btn_back")), StateFilter(None))
async def customer_support_back(message: Message, lang: str) -> None:
    await message.answer(t("menu_title", lang), reply_markup=main_menu(lang))


__all__ = ["router"]
