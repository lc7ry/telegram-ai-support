"""Temporary diagnostic command for retrieving Telegram group chat IDs."""
from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router(name="diagnostic")


@router.message(Command("myid"))
async def cmd_myid(message: Message) -> None:
    """Show the personal Telegram user ID of the person who sent the command."""
    if message.from_user is None:
        await message.answer("I could not identify the sender.")
        return
    await message.answer(
        f"Your Telegram user ID: <code>{message.from_user.id}</code>\n"
        "Add this number to AGENT_IDS in your hosting environment.",
        parse_mode="HTML",
    )


@router.message(Command("chatid"))
async def cmd_chatid(message: Message) -> None:
    """Reply with the numeric ID of the current group or supergroup."""
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Use /chatid inside one of your support groups.")
        return

    title = message.chat.title or "Unnamed group"
    await message.answer(
        f"Group: {title}\nChat ID: <code>{message.chat.id}</code>",
        parse_mode="HTML",
    )


__all__ = ["router"]
