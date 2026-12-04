"""Users service: create, look up and moderate Telegram customers."""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.utils import utcnow
from database.models import User

_SEARCH_FIELDS = ("username", "first_name", "last_name")


async def get_user(session: AsyncSession, user_id: int) -> Optional[User]:
    return await session.get(User, user_id)


async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> Optional[User]:
    return await session.scalar(select(User).where(User.telegram_id == telegram_id))


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    *,
    username: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    language: Optional[str] = None,
) -> Tuple[User, bool]:
    """Return ``(user, created)``; refreshes the profile and last-seen stamp."""
    user = await get_user_by_telegram_id(session, telegram_id)
    created = False
    if user is None:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            language=language or "en",
            first_seen_at=utcnow(),
        )
        session.add(user)
        await session.flush()
        created = True
    else:
        if username is not None:
            user.username = username
        if first_name is not None:
            user.first_name = first_name
        if last_name is not None:
            user.last_name = last_name
    user.last_seen_at = utcnow()
    return user, created


async def touch_user(session: AsyncSession, user: User) -> None:
    user.last_seen_at = utcnow()


async def increment_message_count(session: AsyncSession, user: User, amount: int = 1) -> None:
    user.message_count = (user.message_count or 0) + amount
    user.last_seen_at = utcnow()


async def set_language(session: AsyncSession, user: User, language: str) -> User:
    user.language = (language or "en").lower()
    return user


async def ban_user(session: AsyncSession, user: User, reason: Optional[str] = None) -> User:
    user.is_banned = True
    user.ban_reason = reason
    await session.flush()
    return user


async def unban_user(session: AsyncSession, user: User) -> User:
    user.is_banned = False
    user.ban_reason = None
    await session.flush()
    return user


async def set_internal_notes(session: AsyncSession, user: User, notes: Optional[str]) -> User:
    user.internal_notes = notes
    return user


def _apply_search(statement, search: Optional[str]):
    if not search:
        return statement
    like = f"%{search.strip()}%"
    conditions = [User.username.ilike(like), User.first_name.ilike(like), User.last_name.ilike(like)]
    try:
        conditions.append(User.telegram_id == int(search.strip()))
    except (TypeError, ValueError):
        pass
    return statement.where(or_(*conditions))


async def list_users(
    session: AsyncSession,
    *,
    search: Optional[str] = None,
    banned: Optional[bool] = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[User]:
    statement = select(User)
    if banned is not None:
        statement = statement.where(User.is_banned.is_(banned))
    statement = _apply_search(statement, search)
    statement = statement.order_by(User.last_seen_at.desc().nullslast(), User.id.desc())
    statement = statement.limit(limit).offset(offset)
    return (await session.scalars(statement)).all()


async def count_users(session: AsyncSession, *, banned: Optional[bool] = None) -> int:
    statement = select(func.count()).select_from(User)
    if banned is not None:
        statement = statement.where(User.is_banned.is_(banned))
    return int(await session.scalar(statement) or 0)


async def count_new_users(session: AsyncSession, *, since) -> int:
    statement = select(func.count()).select_from(User).where(User.first_seen_at >= since)
    return int(await session.scalar(statement) or 0)


async def search_users(session: AsyncSession, term: str, *, limit: int = 10) -> List[User]:
    return list(await list_users(session, search=term, limit=limit))
