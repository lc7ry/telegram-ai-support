"""Audit-log service.

Every privileged action (login, ticket change, ban, broadcast, settings edit…)
can be recorded here for accountability. Writes never raise into the caller's
happy path — auditing must not break the action it is describing.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AuditLog

logger = logging.getLogger(__name__)


async def log_action(
    session: AsyncSession,
    *,
    action: str,
    actor_type: str = "system",
    actor_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    extra: Optional[dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> Optional[AuditLog]:
    """Persist one audit entry. Returns ``None`` if logging itself fails."""
    try:
        entry = AuditLog(
            actor_type=actor_type,
            actor_id=actor_id,
            action=action[:64],
            entity_type=entity_type,
            entity_id=entity_id,
            extra=extra,
            ip_address=ip_address,
            user_agent=(user_agent[:255] if user_agent else None),
        )
        session.add(entry)
        await session.flush()
        return entry
    except Exception as exc:  # noqa: BLE001 - never break the caller
        logger.warning("failed to write audit log (%s): %s", action, exc)
        return None


async def recent_logs(
    session: AsyncSession,
    *,
    action: Optional[str] = None,
    actor_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> Sequence[AuditLog]:
    statement = select(AuditLog)
    if action:
        statement = statement.where(AuditLog.action == action)
    if actor_type:
        statement = statement.where(AuditLog.actor_type == actor_type)
    statement = statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    statement = statement.limit(limit).offset(offset)
    return (await session.scalars(statement)).all()


async def logs_for_entity(
    session: AsyncSession, *, entity_type: str, entity_id: int, limit: int = 50
) -> List[AuditLog]:
    statement = (
        select(AuditLog)
        .where(AuditLog.entity_type == entity_type)
        .where(AuditLog.entity_id == entity_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())
