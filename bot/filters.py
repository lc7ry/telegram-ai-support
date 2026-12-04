"""Custom aiogram filters."""
from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from config.settings import settings


class IsAdmin(BaseFilter):
    """True when the sender's Telegram id is in ``ADMIN_IDS``."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        return bool(user and settings.is_admin(user.id))


class IsAgent(BaseFilter):
    """True when the sender is an admin or in ``AGENT_IDS``."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        user = event.from_user
        return bool(user and settings.is_agent(user.id))


__all__ = ["IsAdmin", "IsAgent"]
