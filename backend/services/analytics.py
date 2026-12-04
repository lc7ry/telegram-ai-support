"""Analytics service: aggregates for the dashboard.

All time-series work is done in Python after a single bounded query so the same
code produces identical results on SQLite and PostgreSQL.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.utils import utcnow
from database.models import (
    CustomerFeedback,
    SupportAgent,
    Ticket,
    TicketCategory,
    TicketPriority,
    TicketStatus,
    User,
)

ACTIVE_STATUS_VALUES = [
    TicketStatus.OPEN.value,
    TicketStatus.PENDING.value,
    TicketStatus.ASSIGNED.value,
    TicketStatus.WAITING_CUSTOMER.value,
]


async def _count(session: AsyncSession, *conditions) -> int:
    statement = select(func.count()).select_from(Ticket)
    for condition in conditions:
        statement = statement.where(condition)
    return int(await session.scalar(statement) or 0)


async def tickets_by_status(session: AsyncSession) -> Dict[str, int]:
    rows = (
        await session.execute(select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status))
    ).all()
    result = {status.value: 0 for status in TicketStatus}
    for status, count in rows:
        key = status.value if isinstance(status, TicketStatus) else str(status)
        result[key] = int(count)
    return result


async def tickets_by_priority(session: AsyncSession) -> Dict[str, int]:
    rows = (
        await session.execute(
            select(Ticket.priority, func.count(Ticket.id)).group_by(Ticket.priority)
        )
    ).all()
    result = {priority.value: 0 for priority in TicketPriority}
    for priority, count in rows:
        key = priority.value if isinstance(priority, TicketPriority) else str(priority)
        result[key] = int(count)
    return result


async def tickets_by_category(session: AsyncSession, *, limit: int = 10) -> List[dict]:
    rows = (
        await session.execute(
            select(TicketCategory.name, TicketCategory.slug, func.count(Ticket.id))
            .join(Ticket, Ticket.category_id == TicketCategory.id, isouter=True)
            .group_by(TicketCategory.id)
            .order_by(func.count(Ticket.id).desc())
            .limit(limit)
        )
    ).all()
    return [
        {"name": name, "slug": slug, "count": int(count)} for name, slug, count in rows
    ]


async def tickets_over_time(session: AsyncSession, *, days: int = 14) -> List[dict]:
    """Daily created / resolved counts for the last ``days`` days."""
    days = max(1, min(days, 90))
    start_date = (utcnow() - timedelta(days=days - 1)).date()

    created_rows = (
        await session.execute(
            select(Ticket.created_at).where(Ticket.created_at >= start_date)
        )
    ).scalars().all()
    resolved_rows = (
        await session.execute(
            select(Ticket.resolved_at)
            .where(Ticket.resolved_at.is_not(None))
            .where(Ticket.resolved_at >= start_date)
        )
    ).scalars().all()

    created = Counter(ts.date() for ts in created_rows if ts)
    resolved = Counter(ts.date() for ts in resolved_rows if ts)

    series: List[dict] = []
    for offset in range(days):
        day: date = start_date + timedelta(days=offset)
        series.append(
            {
                "date": day.isoformat(),
                "created": created.get(day, 0),
                "resolved": resolved.get(day, 0),
            }
        )
    return series


async def csat_distribution(session: AsyncSession) -> Dict[int, int]:
    rows = (
        await session.execute(
            select(CustomerFeedback.rating, func.count(CustomerFeedback.id)).group_by(
                CustomerFeedback.rating
            )
        )
    ).all()
    result = {rating: 0 for rating in range(1, 6)}
    for rating, count in rows:
        result[int(rating)] = int(count)
    return result


async def csat_average(session: AsyncSession) -> Optional[float]:
    value = await session.scalar(select(func.avg(CustomerFeedback.rating)))
    return round(float(value), 2) if value is not None else None


async def csat_count(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(CustomerFeedback)) or 0)


async def avg_first_response_minutes(session: AsyncSession) -> Optional[float]:
    rows = (
        await session.execute(
            select(Ticket.created_at, Ticket.first_response_at).where(
                Ticket.first_response_at.is_not(None)
            )
        )
    ).all()
    deltas = [
        (responded - created).total_seconds() / 60.0
        for created, responded in rows
        if created and responded and responded >= created
    ]
    if not deltas:
        return None
    return round(sum(deltas) / len(deltas), 1)


async def avg_resolution_minutes(session: AsyncSession) -> Optional[float]:
    rows = (
        await session.execute(
            select(Ticket.created_at, Ticket.resolved_at).where(Ticket.resolved_at.is_not(None))
        )
    ).all()
    deltas = [
        (resolved - created).total_seconds() / 60.0
        for created, resolved in rows
        if created and resolved and resolved >= created
    ]
    if not deltas:
        return None
    return round(sum(deltas) / len(deltas), 1)


async def active_agents_count(session: AsyncSession) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(SupportAgent).where(SupportAgent.is_active.is_(True))
        )
        or 0
    )


async def tickets_assigned_per_agent(session: AsyncSession, *, limit: int = 10) -> List[dict]:
    rows = (
        await session.execute(
            select(SupportAgent.name, func.count(Ticket.id))
            .join(Ticket, Ticket.assigned_agent_id == SupportAgent.id, isouter=True)
            .where(Ticket.status.in_(ACTIVE_STATUS_VALUES))
            .group_by(SupportAgent.id)
            .order_by(func.count(Ticket.id).desc())
            .limit(limit)
        )
    ).all()
    return [{"name": name, "open": int(count)} for name, count in rows]


async def overview(session: AsyncSession) -> Dict[str, object]:
    """Consolidated dashboard summary."""
    now = utcnow()
    status_counts = await tickets_by_status(session)
    priority_counts = await tickets_by_priority(session)

    open_total = sum(status_counts.get(s, 0) for s in ACTIVE_STATUS_VALUES)
    urgent_open = await _count(
        session,
        Ticket.is_urgent.is_(True),
        Ticket.status.in_(ACTIVE_STATUS_VALUES),
    )
    resolved = status_counts.get(TicketStatus.RESOLVED.value, 0) + status_counts.get(
        TicketStatus.CLOSED.value, 0
    )
    unresolved_after_reply = await _count(
        session,
        Ticket.status.in_(ACTIVE_STATUS_VALUES),
        Ticket.last_customer_message_at.is_not(None),
        Ticket.last_agent_message_at.is_not(None),
    )
    overdue = await _count(
        session,
        Ticket.status.in_(ACTIVE_STATUS_VALUES),
        Ticket.first_response_at.is_(None),
        Ticket.sla_due_at.is_not(None),
        Ticket.sla_due_at < now,
    )

    total_users = int(await session.scalar(select(func.count()).select_from(User)) or 0)
    new_users_7d = int(
        await session.scalar(
            select(func.count()).select_from(User).where(User.first_seen_at >= now - timedelta(days=7))
        )
        or 0
    )

    return {
        "total_tickets": sum(status_counts.values()),
        "open_tickets": open_total,
        "urgent_tickets": urgent_open,
        "resolved_tickets": resolved,
        "overdue_tickets": overdue,
        "awaiting_followup": unresolved_after_reply,
        "total_users": total_users,
        "new_users_7d": new_users_7d,
        "active_agents": await active_agents_count(session),
        "avg_first_response_minutes": await avg_first_response_minutes(session),
        "avg_resolution_minutes": await avg_resolution_minutes(session),
        "csat_average": await csat_average(session),
        "csat_count": await csat_count(session),
        "by_status": status_counts,
        "by_priority": priority_counts,
    }


async def dashboard_payload(session: AsyncSession, *, days: int = 14) -> Dict[str, object]:
    """Everything the Overview screen needs in one call."""
    return {
        "overview": await overview(session),
        "over_time": await tickets_over_time(session, days=days),
        "by_category": await tickets_by_category(session),
        "csat": await csat_distribution(session),
        "agents": await tickets_assigned_per_agent(session),
    }
