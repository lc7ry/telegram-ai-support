"""System settings service + support-hours helpers.

Settings live in the ``system_settings`` table so the dashboard can change them
at runtime. Values fall back to :mod:`config.settings` defaults when a key is
absent, so the app always has a usable configuration.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings as app_settings
from database.models import SystemSetting

logger = logging.getLogger(__name__)

TRUTHY = {"1", "true", "yes", "on", "enabled"}


async def get_setting(session: AsyncSession, key: str) -> Optional[SystemSetting]:
    return await session.scalar(select(SystemSetting).where(SystemSetting.key == key))


async def get_value(session: AsyncSession, key: str, default: Optional[str] = None) -> Optional[str]:
    setting = await get_setting(session, key)
    if setting is None or setting.value is None:
        return default
    return setting.value


async def all_settings(session: AsyncSession) -> Sequence[SystemSetting]:
    return (
        await session.scalars(select(SystemSetting).order_by(SystemSetting.key.asc()))
    ).all()


async def settings_map(session: AsyncSession, *, public_only: bool = False) -> Dict[str, str]:
    statement = select(SystemSetting)
    if public_only:
        statement = statement.where(SystemSetting.is_public.is_(True))
    rows = (await session.scalars(statement)).all()
    return {row.key: row.value for row in rows}


async def set_setting(
    session: AsyncSession,
    key: str,
    value: str,
    *,
    value_type: Optional[str] = None,
    description: Optional[str] = None,
    is_public: Optional[bool] = None,
    updated_by_admin_id: Optional[int] = None,
) -> SystemSetting:
    setting = await get_setting(session, key)
    if setting is None:
        setting = SystemSetting(key=key, value=str(value), value_type=value_type or "string")
        session.add(setting)
    else:
        setting.value = str(value)
        if value_type is not None:
            setting.value_type = value_type
    if description is not None:
        setting.description = description
    if is_public is not None:
        setting.is_public = is_public
    if updated_by_admin_id is not None:
        setting.updated_by_admin_id = updated_by_admin_id
    await session.flush()
    return setting


async def get_bool(session: AsyncSession, key: str, default: bool = False) -> bool:
    raw = await get_value(session, key)
    if raw is None:
        return default
    return raw.strip().lower() in TRUTHY


async def get_int(session: AsyncSession, key: str, default: int = 0) -> int:
    raw = await get_value(session, key)
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


async def get_float(session: AsyncSession, key: str, default: float = 0.0) -> float:
    raw = await get_value(session, key)
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return default


async def delete_setting(session: AsyncSession, key: str) -> bool:
    setting = await get_setting(session, key)
    if setting is None:
        return False
    await session.delete(setting)
    return True


# ────────────────────────────────────────────────── support hours
def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        logger.warning("unknown timezone %r, falling back to UTC", name)
        return ZoneInfo("UTC")


async def support_hours_config(session: AsyncSession) -> Dict[str, object]:
    start = await get_int(session, "support_hours_start", app_settings.support_hours_start)
    end = await get_int(session, "support_hours_end", app_settings.support_hours_end)
    tz_name = await get_value(session, "support_timezone", app_settings.support_timezone) or "UTC"
    days: List[int] = list(app_settings.support_days)
    return {"start": start, "end": end, "timezone": tz_name, "days": days}


async def is_within_support_hours(
    session: AsyncSession, *, now: Optional[datetime] = None
) -> bool:
    config = await support_hours_config(session)
    zone = _zone(str(config["timezone"]))
    moment = (now or datetime.now(timezone.utc)).astimezone(zone)

    if moment.weekday() not in config["days"]:  # type: ignore[operator]
        return False

    start, end = int(config["start"]), int(config["end"])
    if start == end:
        return True
    if start < end:
        return start <= moment.hour < end
    # Overnight window, e.g. 22 -> 06.
    return moment.hour >= start or moment.hour < end
