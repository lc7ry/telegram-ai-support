"""Customer Support submenu for account and deposit options."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import Message

from bot.i18n import t, variants
from bot.keyboards import customer_support_menu, main_menu

router = Router(name="account_requests")


@router.message(F.text.in_(variants("btn_customer_support")), StateFilter(None))
async def customer_support_start(message: Message, lang: str) -> None:
    """Open the Customers submenu."""
    await message.answer(
        t("customer_support_menu_title", lang),
        reply_markup=customer_support_menu(lang),
    )


@router.message(F.text.in_(variants("btn_deposit")), StateFilter(None))
@router.message(F.text.in_(variants("btn_new_account")), StateFilter(None))
async def account_option_unavailable(message: Message, lang: str) -> None:
    """Tell the customer these options are temporarily unavailable and keep them in the submenu."""
    await message.answer(
        t("account_group_unavailable", lang),
        reply_markup=customer_support_menu(lang),
    )


@router.message(F.text.in_(variants("btn_back")), StateFilter(None))
async def customer_support_back(message: Message, lang: str) -> None:
    """Return from the Customers submenu to the main menu."""
    await message.answer(t("menu_title", lang), reply_markup=main_menu(lang))


__all__ = ["router"]
