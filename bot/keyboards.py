"""Telegram keyboards (reply menus and inline buttons)."""
from __future__ import annotations

from typing import Iterable, Sequence

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from bot.i18n import t


def main_menu(lang: str, *, is_admin: bool = False) -> ReplyKeyboardMarkup:
    """The current customer menu, with restricted tools shown only to admins."""
    rows = [
        [KeyboardButton(text=t("btn_urgent", lang))],
        [KeyboardButton(text=t("btn_customer_support", lang))],
        *(
            [
                [KeyboardButton(text=t("btn_audit", lang))],
                [KeyboardButton(text=t("btn_closed_tickets", lang))],
            ]
            if is_admin
            else []
        ),
        [KeyboardButton(text=t("btn_language", lang))],
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def customer_support_menu(lang: str) -> ReplyKeyboardMarkup:
    """Account and deposit request submenu."""
    rows = [
        [KeyboardButton(text=t("btn_new_account", lang)), KeyboardButton(text=t("btn_deposit", lang))],
        [KeyboardButton(text=t("btn_back", lang))],
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def document_type_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t("btn_passport", lang)), KeyboardButton(text=t("btn_national_id", lang))],
            [KeyboardButton(text=t("btn_cancel", lang))],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def yes_no_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t("btn_yes", lang)), KeyboardButton(text=t("btn_no", lang))],
            [KeyboardButton(text=t("btn_cancel", lang))],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

def cancel_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("btn_cancel", lang))]], resize_keyboard=True
    )


def back_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("btn_back", lang))]], resize_keyboard=True
    )


def language_keyboard() -> InlineKeyboardMarkup:
    from bot.i18n import LANGUAGES

    buttons = [
        [InlineKeyboardButton(text=label, callback_data=f"lang:{code}")]
        for code, label in LANGUAGES.items()
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def tickets_keyboard(tickets: Sequence, lang: str) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{ticket.public_ref} · {t('status_' + _status_value(ticket), lang)}",
                callback_data=f"ticket:{ticket.id}",
            )
        ]
        for ticket in tickets
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def faq_keyboard(entries: Iterable, lang: str) -> InlineKeyboardMarkup:
    rows = []
    for entry in entries:
        question = (entry.question or "")[:58]
        rows.append([InlineKeyboardButton(text=f"❓ {question}", callback_data=f"faq:{entry.id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def csat_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    stars = [
        InlineKeyboardButton(text="⭐" * rating, callback_data=f"csat:{ticket_id}:{rating}")
        for rating in range(1, 6)
    ]
    return InlineKeyboardMarkup(inline_keyboard=[stars[:3], stars[3:]])


def urgent_forward_keyboard(ticket_id: int, lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=t("take_ownership", lang), callback_data=f"own:{ticket_id}")]
        ]
    )


def _status_value(ticket) -> str:
    status = getattr(ticket, "status", "open")
    return status.value if hasattr(status, "value") else str(status)


__all__ = [
    "main_menu",
    "customer_support_menu",
    "cancel_menu",
    "document_type_menu",
    "yes_no_menu",
    "back_menu",
    "language_keyboard",
    "tickets_keyboard",
    "faq_keyboard",
    "csat_keyboard",
    "urgent_forward_keyboard",
]
