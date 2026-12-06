"""Start, help, menu and language handlers."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services import users as users_service
from bot import services as bot_services
from bot.i18n import LANGUAGES, normalize_lang, t, variants
from bot.keyboards import language_keyboard, main_menu
from config.settings import settings
from database.models import User

router = Router(name="start")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


def _is_menu_text(text: str | None) -> bool:
    if not text:
        return False
    return any(text == v for key in ("btn_urgent", "btn_customer_support", "btn_deposit", "btn_new_account", "btn_audit", "btn_closed_tickets", "btn_language", "btn_back", "btn_cancel") for v in variants(key))


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext, user: User, lang: str) -> None:
    await state.clear()
    await message.answer(
        t("welcome", lang, app=settings.app_name), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id)))
    )


@router.message(Command("help"))
async def cmd_help(message: Message, state: FSMContext, user: User, lang: str) -> None:
    await state.clear()
    await message.answer(t("help", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


@router.message(Command("menu"))
@router.message(F.text.in_(variants("btn_back")), StateFilter(None))
async def cmd_menu(message: Message, state: FSMContext, user: User, lang: str) -> None:
    await state.clear()
    await message.answer(t("menu_title", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


@router.message(Command("language"))
@router.message(F.text.in_(variants("btn_language")), StateFilter(None))
async def cmd_language(message: Message, state: FSMContext, user: User, lang: str) -> None:
    await state.clear()
    await message.answer(t("choose_language", lang), reply_markup=language_keyboard())


@router.callback_query(F.data.startswith("lang:"))
async def on_language(callback: CallbackQuery, session: AsyncSession, user: User) -> None:
    code = normalize_lang((callback.data or "").split(":", 1)[1])
    await users_service.set_language(session, user, code)
    await session.flush()
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001
        pass
    await callback.answer()
    await callback.message.answer(t("language_set", code), reply_markup=main_menu(code, is_admin=bool(callback.from_user and settings.is_admin(callback.from_user.id))))


__all__ = ["router", "_is_menu_text", "LANGUAGES"]
