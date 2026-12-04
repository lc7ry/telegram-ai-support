"""Ask-a-question (AI) and contact-support handlers."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import services as bot_services
from backend.services import tickets as bot_services_ticket_service
from bot.i18n import t, variants
from bot.keyboards import cancel_menu, main_menu
from bot.states import AskQuestion
from database.models import User

router = Router(name="support")


@router.message(F.text.in_(variants("btn_ask")), StateFilter(None))
async def ask_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(AskQuestion.waiting)
    await message.answer(t("ask_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(AskQuestion.waiting, F.text.in_(variants("btn_cancel")))
async def ask_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang))


@router.message(AskQuestion.waiting, F.text)
async def ask_process(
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
        await message.answer(t("ask_prompt", lang))
        return
    await state.clear()

    active = await bot_services_ticket_service.get_user_tickets(
        session, user.id, active_only=True, limit=1
    )
    if active:
        await bot_services.forward_customer_message(
            bot, session, active[0], user, message, content=text
        )
        return

    await bot_services.handle_question(
        bot, message, session, user, lang, text, within_hours=within_hours
    )


@router.message(F.text.in_(variants("btn_contact")), StateFilter(None))
async def contact_support(message: Message, session: AsyncSession, user: User, lang: str) -> None:
    await message.answer(t("contact_text", lang), reply_markup=main_menu(lang))


__all__ = ["router"]
