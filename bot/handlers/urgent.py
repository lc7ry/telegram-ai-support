"""Urgent-support escalation flow."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot import services as bot_services
from bot.i18n import t, variants
from bot.keyboards import cancel_menu, main_menu
from bot.states import UrgentSupport
from config.settings import settings
from database.models import User

router = Router(name="urgent")


def _subject(text: str) -> str:
    cleaned = " ".join((text or "").split())
    return cleaned[:80] or "Urgent request"


@router.message(F.text.in_(variants("btn_urgent")), StateFilter(None))
async def urgent_start(message: Message, state: FSMContext, lang: str) -> None:
    await state.set_state(UrgentSupport.subject)
    await message.answer(t("urgent_subject_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(UrgentSupport.subject, F.text.in_(variants("btn_cancel")))
@router.message(UrgentSupport.details, F.text.in_(variants("btn_cancel")))
async def urgent_cancel(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t("cancelled", lang), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id))))


@router.message(UrgentSupport.subject, F.text)
async def urgent_subject_received(message: Message, state: FSMContext, lang: str) -> None:
    subject = _subject(message.text or "")
    if not subject:
        await message.answer(t("urgent_subject_prompt", lang), reply_markup=cancel_menu(lang))
        return
    await state.update_data(urgent_subject=subject)
    await state.set_state(UrgentSupport.details)
    await message.answer(t("urgent_details_prompt", lang), reply_markup=cancel_menu(lang))


@router.message(UrgentSupport.details, F.text)
async def urgent_process(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    user: User,
    lang: str,
    bot: Bot,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(t("urgent_details_prompt", lang), reply_markup=cancel_menu(lang))
        return
    data = await state.get_data()
    subject = _subject(data.get("urgent_subject", "Urgent request"))
    await state.clear()

    classification = await bot_services.classify_message(text, lang)
    ticket = await bot_services.open_ticket(
        session,
        user,
        subject=subject,
        text=text,
        classification=classification,
        forced_urgent=True,
        urgency_reason=f"customer-marked urgent: {classification.reason}" if classification.reason else "customer-marked urgent",
    )
    await bot_services.notify_admins_new_ticket(session, ticket, user)
    await bot_services.forward_urgent(
        bot, session, ticket, user, reason=ticket.urgency_reason or "", message_text=text
    )

    await message.answer(
        t("urgent_received", lang, ref=ticket.public_ref), reply_markup=main_menu(lang, is_admin=bool(message.from_user and settings.is_admin(message.from_user.id)))
    )


__all__ = ["router"]
