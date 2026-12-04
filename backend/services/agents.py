"""Agents and administrators service.

Covers two related concerns:

* **Support agents** — the humans who get tickets assigned (linked to Telegram).
* **Administrators** — dashboard accounts with a role, password auth and
  lockout protection.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.security import hash_password, verify_password
from backend.services.utils import plus_minutes, utcnow
from database.models import (
    Administrator,
    AdminRole,
    SupportAgent,
    Ticket,
    TicketStatus,
)

LOGIN_LOCK_THRESHOLD = 5
LOGIN_LOCK_MINUTES = 15

ACTIVE_TICKET_STATUS_VALUES = [
    TicketStatus.OPEN.value,
    TicketStatus.PENDING.value,
    TicketStatus.ASSIGNED.value,
    TicketStatus.WAITING_CUSTOMER.value,
]


# ══════════════════════════════════════════════════ support agents
async def get_agent(session: AsyncSession, agent_id: int) -> Optional[SupportAgent]:
    return await session.get(SupportAgent, agent_id)


async def get_agent_by_telegram_id(session: AsyncSession, telegram_id: int) -> Optional[SupportAgent]:
    return await session.scalar(select(SupportAgent).where(SupportAgent.telegram_id == telegram_id))


async def get_agent_by_name(session: AsyncSession, name: str) -> Optional[SupportAgent]:
    if not name:
        return None
    return await session.scalar(select(SupportAgent).where(SupportAgent.name == name))


async def get_or_create_agent(
    session: AsyncSession,
    telegram_id: int,
    name: str,
    *,
    username: Optional[str] = None,
    administrator_id: Optional[int] = None,
) -> SupportAgent:
    agent = await get_agent_by_telegram_id(session, telegram_id)
    if agent is None:
        agent = SupportAgent(
            telegram_id=telegram_id,
            name=name[:128],
            username=username,
            administrator_id=administrator_id,
        )
        session.add(agent)
        await session.flush()
    else:
        if name:
            agent.name = name[:128]
        if username is not None:
            agent.username = username
        if administrator_id is not None:
            agent.administrator_id = administrator_id
    return agent


async def list_agents(
    session: AsyncSession, *, active_only: bool = True, available_only: bool = False
) -> Sequence[SupportAgent]:
    statement = select(SupportAgent)
    if active_only:
        statement = statement.where(SupportAgent.is_active.is_(True))
    if available_only:
        statement = statement.where(SupportAgent.is_available.is_(True))
    statement = statement.order_by(SupportAgent.name.asc())
    return (await session.scalars(statement)).all()


async def set_availability(session: AsyncSession, agent: SupportAgent, available: bool) -> SupportAgent:
    agent.is_available = available
    await session.flush()
    return agent


async def set_agent_active(session: AsyncSession, agent: SupportAgent, active: bool) -> SupportAgent:
    agent.is_active = active
    await session.flush()
    return agent


async def agent_open_counts(session: AsyncSession) -> Dict[int, int]:
    """Map ``agent_id -> number of active tickets`` currently assigned."""
    statement = (
        select(Ticket.assigned_agent_id, func.count(Ticket.id))
        .where(Ticket.assigned_agent_id.is_not(None))
        .where(Ticket.status.in_(ACTIVE_TICKET_STATUS_VALUES))
        .group_by(Ticket.assigned_agent_id)
    )
    rows = (await session.execute(statement)).all()
    return {int(agent_id): int(count) for agent_id, count in rows if agent_id is not None}


async def pick_best_agent(session: AsyncSession) -> Optional[SupportAgent]:
    """Least-loaded available, active agent that is under its concurrency cap."""
    agents = await list_agents(session, active_only=True, available_only=True)
    if not agents:
        return None
    loads = await agent_open_counts(session)
    best: Optional[SupportAgent] = None
    best_load = None
    for agent in agents:
        load = loads.get(agent.id, 0)
        cap = agent.max_concurrent or 0
        if cap and load >= cap:
            continue
        if best is None or load < best_load:  # type: ignore[operator]
            best, best_load = agent, load
    return best


# ══════════════════════════════════════════════════ administrators
async def get_administrator(session: AsyncSession, admin_id: int) -> Optional[Administrator]:
    return await session.get(Administrator, admin_id)


async def get_admin_by_username(session: AsyncSession, username: str) -> Optional[Administrator]:
    if not username:
        return None
    return await session.scalar(
        select(Administrator).where(func.lower(Administrator.username) == username.strip().lower())
    )


async def get_admin_by_email(session: AsyncSession, email: str) -> Optional[Administrator]:
    if not email:
        return None
    return await session.scalar(select(Administrator).where(Administrator.email == email.strip().lower()))


async def list_administrators(
    session: AsyncSession, *, active_only: bool = False
) -> Sequence[Administrator]:
    statement = select(Administrator)
    if active_only:
        statement = statement.where(Administrator.is_active.is_(True))
    statement = statement.order_by(Administrator.username.asc())
    return (await session.scalars(statement)).all()


async def create_administrator(
    session: AsyncSession,
    *,
    username: str,
    password: str,
    email: Optional[str] = None,
    full_name: Optional[str] = None,
    role: AdminRole = AdminRole.AGENT,
    is_active: bool = True,
) -> Administrator:
    admin = Administrator(
        username=username.strip(),
        email=(email.strip().lower() if email else None),
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
    )
    session.add(admin)
    await session.flush()
    return admin


async def set_admin_password(session: AsyncSession, admin: Administrator, password: str) -> Administrator:
    admin.password_hash = hash_password(password)
    admin.failed_logins = 0
    admin.locked_until = None
    await session.flush()
    return admin


async def set_admin_active(session: AsyncSession, admin: Administrator, active: bool) -> Administrator:
    admin.is_active = active
    await session.flush()
    return admin


async def set_admin_role(session: AsyncSession, admin: Administrator, role: AdminRole) -> Administrator:
    admin.role = role
    await session.flush()
    return admin


async def record_login_success(session: AsyncSession, admin: Administrator) -> Administrator:
    admin.last_login_at = utcnow()
    admin.failed_logins = 0
    admin.locked_until = None
    await session.flush()
    return admin


def is_locked(admin: Administrator) -> bool:
    return admin.locked_until is not None and admin.locked_until > utcnow()


async def record_login_failure(session: AsyncSession, admin: Administrator) -> bool:
    """Increment the failure counter; lock the account after too many tries.

    Returns ``True`` when the account is now locked.
    """
    admin.failed_logins = (admin.failed_logins or 0) + 1
    if admin.failed_logins >= LOGIN_LOCK_THRESHOLD:
        admin.locked_until = plus_minutes(LOGIN_LOCK_MINUTES)
        await session.flush()
        return True
    await session.flush()
    return False


async def authenticate(
    session: AsyncSession, username: str, password: str
) -> Optional[Administrator]:
    """Verify credentials, enforcing active + lockout rules.

    Returns the administrator on success, ``None`` on any failure.
    """
    admin = await get_admin_by_username(session, username)
    if admin is None or not admin.is_active:
        return None
    if is_locked(admin):
        return None
    if not verify_password(password, admin.password_hash):
        await record_login_failure(session, admin)
        return None
    await record_login_success(session, admin)
    return admin
