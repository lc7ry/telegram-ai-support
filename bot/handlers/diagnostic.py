"""Temporary diagnostic command for retrieving Telegram group chat IDs."""
from __future__ import annotations

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message

from config.settings import settings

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


@router.message(Command("checkgroups"))
async def cmd_checkgroups(message: Message, bot: Bot) -> None:
    """پشکنینی پەیوەندی گرووپەکانی پرسیار و بەپەلە."""
    if message.from_user is None or not settings.is_admin(message.from_user.id):
        await message.answer("⛔ ئەم فەرمانە تەنها بۆ ئەدمینە.")
        return

    me = await bot.get_me()
    checks = (
        ("گرووپی پرسیارەکان", settings.support_group_id),
        ("گرووپی بەپەلە", settings.urgent_group_id),
    )
    lines = ["🔎 <b>پشکنینی گرووپەکانی پشتگیری</b>"]
    for label, chat_id in checks:
        if not chat_id:
            lines.append(f"\n❌ <b>{label}:</b> ئایدی گرووپ لە FadeHost دانەنراوە.")
            continue
        try:
            chat = await bot.get_chat(chat_id)
            member = await bot.get_chat_member(chat_id, me.id)
            status = getattr(member, "status", "unknown")
            forum = bool(getattr(chat, "is_forum", False))
            can_manage = bool(getattr(member, "can_manage_topics", False))
            lines.append(
                f"\n{'✅' if status in {'administrator', 'creator'} else '⚠️'} "
                f"<b>{label}:</b> {chat.title or chat_id}\n"
                f"ئایدی: <code>{chat_id}</code>\n"
                f"دۆخی بۆت: <code>{status}</code> · تاپیک: "
                f"{'چالاک' if forum else 'ناچالاک'} · بەڕێوەبردنی تاپیک: "
                f"{'بەڵێ' if can_manage else 'نەخێر'}"
            )
        except Exception as exc:
            lines.append(
                f"\n❌ <b>{label}:</b> نەتوانرا بگەینە گرووپەکە. "
                f"<code>{type(exc).__name__}</code>"
            )

    await message.answer("\n".join(lines), parse_mode="HTML")


__all__ = ["router"]
