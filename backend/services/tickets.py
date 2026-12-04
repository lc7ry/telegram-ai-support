"""Tickets service: the heart of the support workflow.

Everything that mutates a ticket lives here so the bot, the dashboard and the
background jobs all follow exactly the same rules (status transitions, SLA
bookkeeping, first-response tracking, assignment history, duplicate detection).
Services never commit — the caller owns the transaction.
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Set

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ai.knowledge_base import tokenize
from backend.services.utils import generate_ref, plus_minutes, utcnow
from config.settings import settings
from database.models import (
    ContentType,
    CustomerFeedback,
    Message,
    MessageDirection,
    SenderType,
    Ticket,
    TicketAssignment,
    TicketCategory,
    TicketPriority,
    TicketSource,
    TicketStatus,
    TicketStatusHistory,
    User,
)

ACTIVE_STATUSES: Set[TicketStatus] = {
    TicketStatus.OPEN,
    TicketStatus.PENDING,
    TicketStatus.ASSIGNED,
    TicketStatus.WAITING_CUSTOMER,
}
TERMINAL_STATUSES: Set[TicketStatus] = {TicketStatus.RESOLVED, TicketStatus.CLOSED}

_DUPLICATE_THRESHOLD = 0.6


# ───────────────────────────────────────────────────────────── helpers
def sla_minutes(priority: TicketPriority, is_urgent: bool = False) -> int:
    if priority == TicketPriority.CRITICAL or is_urgent:
        return settings.sla_urgent_minutes
    return settings.sla_first_response_minutes


def _new_ref() -> str:
    return generate_ref("TKT", 6)


async def _unique_ref(session: AsyncSession) -> str:
    for _ in range(8):
        ref = _new_ref()
        exists = await session.scalar(select(Ticket.id).where(Ticket.public_ref == ref))
        if not exists:
            return ref
    return f"TKT-{utcnow().strftime('%Y%m%d%H%M%S')}"


async def get_category_by_slug(session: AsyncSession, slug: Optional[str]) -> Optional[TicketCategory]:
    if not slug:
        return None
    return await session.scalar(select(TicketCategory).where(TicketCategory.slug == slug.strip().lower()))


# ───────────────────────────────────────────────────────────── create
async def create_ticket(
    session: AsyncSession,
    user: User,
    *,
    subject: str,
    priority: TicketPriority = TicketPriority.NORMAL,
    is_urgent: bool = False,
    urgency_reason: Optional[str] = None,
    category_id: Optional[int] = None,
    category_slug: Optional[str] = None,
    language: Optional[str] = None,
    source: TicketSource = TicketSource.BOT,
    channel: str = "telegram",
    ai_summary: Optional[str] = None,
    ai_confidence: Optional[float] = None,
    status: TicketStatus = TicketStatus.OPEN,
) -> Ticket:
    """Create a ticket, set its SLA clock and record the initial status."""
    if category_id is None and category_slug:
        category = await get_category_by_slug(session, category_slug)
        category_id = category.id if category else None

    now = utcnow()
    ticket = Ticket(
        public_ref=await _unique_ref(session),
        user_id=user.id,
        category_id=category_id,
        subject=(subject or "Support request")[:255],
        status=status,
        priority=priority,
        is_urgent=is_urgent or priority == TicketPriority.CRITICAL,
        urgency_reason=urgency_reason,
        source=source,
        channel=channel,
        language=language or user.language or "en",
        ai_summary=ai_summary,
        ai_confidence=ai_confidence,
        last_customer_message_at=now,
        sla_due_at=plus_minutes(sla_minutes(priority, is_urgent)),
    )
    session.add(ticket)
    await session.flush()

    session.add(
        TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=None,
            to_status=ticket.status.value,
            note="Ticket created",
        )
    )
    return ticket


# ───────────────────────────────────────────────────────────── reads
async def get_ticket(session: AsyncSession, ticket_id: int) -> Optional[Ticket]:
    return await session.get(Ticket, ticket_id)


async def get_ticket_by_ref(session: AsyncSession, public_ref: str) -> Optional[Ticket]:
    if not public_ref:
        return None
    return await session.scalar(select(Ticket).where(Ticket.public_ref == public_ref.strip().upper()))


async def load_ticket(session: AsyncSession, ticket_id: int) -> Optional[Ticket]:
    """Ticket with user, category, assignee and messages eagerly loaded."""
    return await session.scalar(
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .options(
            selectinload(Ticket.user),
            selectinload(Ticket.category),
            selectinload(Ticket.assigned_agent),
            selectinload(Ticket.messages),
        )
    )


def _apply_ticket_filters(
    statement,
    *,
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    is_urgent: Optional[bool] = None,
    assigned_agent_id: Optional[int] = None,
    user_id: Optional[int] = None,
    active_only: bool = False,
    search: Optional[str] = None,
):
    if status is not None:
        statement = statement.where(Ticket.status == status)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if is_urgent is not None:
        statement = statement.where(Ticket.is_urgent.is_(is_urgent))
    if assigned_agent_id is not None:
        statement = statement.where(Ticket.assigned_agent_id == assigned_agent_id)
    if user_id is not None:
        statement = statement.where(Ticket.user_id == user_id)
    if active_only:
        statement = statement.where(Ticket.status.in_([s.value for s in ACTIVE_STATUSES]))
    if search:
        like = f"%{search.strip()}%"
        statement = statement.where(
            or_(Ticket.subject.ilike(like), Ticket.public_ref.ilike(like))
        )
    return statement


async def list_tickets(
    session: AsyncSession,
    *,
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    is_urgent: Optional[bool] = None,
    assigned_agent_id: Optional[int] = None,
    user_id: Optional[int] = None,
    active_only: bool = False,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    order: str = "newest",
) -> Sequence[Ticket]:
    statement = select(Ticket).options(
        selectinload(Ticket.user), selectinload(Ticket.category)
    )
    statement = _apply_ticket_filters(
        statement,
        status=status,
        priority=priority,
        is_urgent=is_urgent,
        assigned_agent_id=assigned_agent_id,
        user_id=user_id,
        active_only=active_only,
        search=search,
    )
    if order == "oldest":
        statement = statement.order_by(Ticket.created_at.asc(), Ticket.id.asc())
    elif order == "priority":
        priority_order = case(
            (Ticket.priority == TicketPriority.CRITICAL, 0),
            (Ticket.priority == TicketPriority.HIGH, 1),
            (Ticket.priority == TicketPriority.NORMAL, 2),
            (Ticket.priority == TicketPriority.LOW, 3),
            else_=4,
        )
        statement = statement.order_by(priority_order, Ticket.created_at.asc())
    else:
        statement = statement.order_by(Ticket.created_at.desc(), Ticket.id.desc())
    statement = statement.limit(limit).offset(offset)
    return (await session.scalars(statement)).all()


async def count_tickets(
    session: AsyncSession,
    *,
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    is_urgent: Optional[bool] = None,
    assigned_agent_id: Optional[int] = None,
    user_id: Optional[int] = None,
    active_only: bool = False,
    search: Optional[str] = None,
) -> int:
    statement = select(func.count()).select_from(Ticket)
    statement = _apply_ticket_filters(
        statement,
        status=status,
        priority=priority,
        is_urgent=is_urgent,
        assigned_agent_id=assigned_agent_id,
        user_id=user_id,
        active_only=active_only,
        search=search,
    )
    return int(await session.scalar(statement) or 0)


async def get_user_tickets(
    session: AsyncSession, user_id: int, *, active_only: bool = False, limit: int = 20
) -> Sequence[Ticket]:
    return await list_tickets(session, user_id=user_id, active_only=active_only, limit=limit)


# ───────────────────────────────────────────────────────────── messages
async def add_message(
    session: AsyncSession,
    ticket: Ticket,
    *,
    direction: MessageDirection,
    sender_type: SenderType,
    content: str = "",
    content_type: ContentType = ContentType.TEXT,
    user_id: Optional[int] = None,
    admin_id: Optional[int] = None,
    agent_id: Optional[int] = None,
    file_id: Optional[str] = None,
    file_path: Optional[str] = None,
    caption: Optional[str] = None,
    extra: Optional[dict] = None,
    ai_confidence: Optional[float] = None,
    ai_sources: Optional[list] = None,
    telegram_message_id: Optional[int] = None,
) -> Message:
    """Append a message and keep the ticket's response timers in sync."""
    now = utcnow()
    message = Message(
        ticket_id=ticket.id,
        direction=direction,
        sender_type=sender_type,
        user_id=user_id,
        admin_id=admin_id,
        agent_id=agent_id,
        content=content or "",
        content_type=content_type,
        file_id=file_id,
        file_path=file_path,
        caption=caption,
        extra=extra,
        ai_confidence=ai_confidence,
        ai_sources=ai_sources,
        telegram_message_id=telegram_message_id,
    )
    session.add(message)

    if direction == MessageDirection.INBOUND:
        ticket.last_customer_message_at = now
    elif direction == MessageDirection.OUTBOUND:
        ticket.last_agent_message_at = now
        if ticket.first_response_at is None and sender_type in {
            SenderType.AGENT,
            SenderType.ADMIN,
        }:
            ticket.first_response_at = now

    await session.flush()
    return message


async def list_messages(session: AsyncSession, ticket_id: int) -> Sequence[Message]:
    statement = (
        select(Message)
        .where(Message.ticket_id == ticket_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    return (await session.scalars(statement)).all()


async def mark_messages_read(session: AsyncSession, ticket_id: int) -> int:
    messages = await list_messages(session, ticket_id)
    changed = 0
    for message in messages:
        if not message.is_read:
            message.is_read = True
            changed += 1
    return changed


# ───────────────────────────────────────────────────────────── status
async def change_status(
    session: AsyncSession,
    ticket: Ticket,
    new_status: TicketStatus,
    *,
    admin_id: Optional[int] = None,
    user_id: Optional[int] = None,
    note: Optional[str] = None,
) -> Ticket:
    """Transition a ticket and journal the change."""
    if ticket.status == new_status:
        return ticket

    previous = ticket.status
    ticket.status = new_status
    now = utcnow()

    if new_status == TicketStatus.RESOLVED:
        ticket.resolved_at = now
    elif new_status == TicketStatus.CLOSED:
        ticket.closed_at = now
        if ticket.resolved_at is None:
            ticket.resolved_at = now
    elif new_status in ACTIVE_STATUSES:
        # Reopening clears the terminal timestamps.
        ticket.resolved_at = None
        ticket.closed_at = None

    session.add(
        TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=previous.value if previous else None,
            to_status=new_status.value,
            changed_by_admin_id=admin_id,
            changed_by_user_id=user_id,
            note=note,
        )
    )
    await session.flush()
    return ticket


async def resolve_ticket(
    session: AsyncSession, ticket: Ticket, *, admin_id: Optional[int] = None, note: Optional[str] = None
) -> Ticket:
    return await change_status(
        session, ticket, TicketStatus.RESOLVED, admin_id=admin_id, note=note or "Resolved"
    )


async def close_ticket(
    session: AsyncSession, ticket: Ticket, *, admin_id: Optional[int] = None, note: Optional[str] = None
) -> Ticket:
    return await change_status(
        session, ticket, TicketStatus.CLOSED, admin_id=admin_id, note=note or "Closed"
    )


async def reopen_ticket(
    session: AsyncSession, ticket: Ticket, *, admin_id: Optional[int] = None, note: Optional[str] = None
) -> Ticket:
    return await change_status(
        session, ticket, TicketStatus.OPEN, admin_id=admin_id, note=note or "Reopened"
    )


async def set_waiting_customer(session: AsyncSession, ticket: Ticket, *, admin_id: Optional[int] = None) -> Ticket:
    return await change_status(
        session, ticket, TicketStatus.WAITING_CUSTOMER, admin_id=admin_id, note="Waiting for customer"
    )


async def escalate_ticket(
    session: AsyncSession,
    ticket: Ticket,
    *,
    reason: Optional[str] = None,
    admin_id: Optional[int] = None,
    to_critical: bool = True,
) -> Ticket:
    """Flag a ticket as escalated (and bump priority if asked)."""
    ticket.is_escalated = True
    if reason:
        ticket.urgency_reason = reason
    if to_critical and ticket.priority != TicketPriority.CRITICAL:
        ticket.priority = TicketPriority.CRITICAL
        ticket.is_urgent = True
        ticket.sla_due_at = plus_minutes(sla_minutes(TicketPriority.CRITICAL, True))
    session.add(
        TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=ticket.status.value,
            to_status=ticket.status.value,
            changed_by_admin_id=admin_id,
            note=f"Escalated: {reason or 'manual'}",
        )
    )
    await session.flush()
    return ticket


async def set_summary(
    session: AsyncSession, ticket: Ticket, summary: Optional[str], confidence: Optional[float] = None
) -> Ticket:
    ticket.ai_summary = summary
    if confidence is not None:
        ticket.ai_confidence = confidence
    return ticket


# ───────────────────────────────────────────────────────────── assignment
async def assign_ticket(
    session: AsyncSession,
    ticket: Ticket,
    *,
    agent_id: Optional[int] = None,
    admin_id: Optional[int] = None,
    assigned_by_admin_id: Optional[int] = None,
    note: Optional[str] = None,
) -> Ticket:
    """Assign (or reassign) a ticket and record the assignment history."""
    ticket.assigned_agent_id = agent_id
    ticket.assigned_admin_id = admin_id

    session.add(
        TicketAssignment(
            ticket_id=ticket.id,
            assigned_agent_id=agent_id,
            assigned_admin_id=admin_id,
            assigned_by_admin_id=assigned_by_admin_id,
            note=note,
        )
    )

    if ticket.status in {TicketStatus.OPEN, TicketStatus.PENDING}:
        previous = ticket.status
        ticket.status = TicketStatus.ASSIGNED
        session.add(
            TicketStatusHistory(
                ticket_id=ticket.id,
                from_status=previous.value,
                to_status=TicketStatus.ASSIGNED.value,
                changed_by_admin_id=assigned_by_admin_id,
                note=note or "Assigned",
            )
        )
    await session.flush()
    return ticket


async def unassign_ticket(
    session: AsyncSession, ticket: Ticket, *, by_admin_id: Optional[int] = None
) -> Ticket:
    return await assign_ticket(
        session, ticket, agent_id=None, admin_id=None, assigned_by_admin_id=by_admin_id, note="Unassigned"
    )


# ───────────────────────────────────────────────────────────── duplicates
async def find_duplicate(
    session: AsyncSession,
    user_id: int,
    text: str,
    *,
    within_minutes: int = 180,
) -> Optional[Ticket]:
    """Return a recent, still-active ticket from the same user that looks the same."""
    query_tokens = set(tokenize(text or ""))
    if not query_tokens:
        return None

    cutoff = plus_minutes(-within_minutes)
    candidates = (
        await session.scalars(
            select(Ticket)
            .where(Ticket.user_id == user_id)
            .where(Ticket.status.in_([s.value for s in ACTIVE_STATUSES]))
            .where(Ticket.created_at >= cutoff)
            .order_by(Ticket.created_at.desc())
            .limit(5)
        )
    ).all()

    for candidate in candidates:
        entry_tokens = set(tokenize(candidate.subject or ""))
        if not entry_tokens:
            continue
        overlap = len(query_tokens & entry_tokens) / max(len(query_tokens), 1)
        if overlap >= _DUPLICATE_THRESHOLD:
            return candidate
    return None


# ───────────────────────────────────────────────────────────── feedback
async def add_feedback(
    session: AsyncSession,
    ticket: Ticket,
    *,
    user_id: int,
    rating: int,
    comment: Optional[str] = None,
) -> CustomerFeedback:
    """Record a CSAT rating (1–5) for a ticket (idempotent per ticket)."""
    rating = max(1, min(5, int(rating)))
    existing = await session.scalar(
        select(CustomerFeedback).where(CustomerFeedback.ticket_id == ticket.id)
    )
    if existing is not None:
        existing.rating = rating
        existing.comment = comment
        await session.flush()
        return existing

    feedback = CustomerFeedback(
        ticket_id=ticket.id,
        user_id=user_id,
        rating=rating,
        comment=comment,
    )
    session.add(feedback)
    await session.flush()
    return feedback


# ───────────────────────────────────────────────────────────── SLA helpers
async def overdue_tickets(session: AsyncSession, *, limit: int = 50) -> List[Ticket]:
    """Active tickets whose first-response SLA has passed."""
    now = utcnow()
    statement = (
        select(Ticket)
        .options(selectinload(Ticket.user))
        .where(Ticket.status.in_([s.value for s in ACTIVE_STATUSES]))
        .where(Ticket.first_response_at.is_(None))
        .where(Ticket.sla_due_at.is_not(None))
        .where(Ticket.sla_due_at < now)
        .order_by(Ticket.sla_due_at.asc())
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())


async def longest_waiting(session: AsyncSession, *, limit: int = 50) -> List[Ticket]:
    now = utcnow()
    statement = (
        select(Ticket)
        .where(Ticket.status.in_([s.value for s in ACTIVE_STATUSES]))
        .where(Ticket.last_customer_message_at.is_not(None))
        .where(Ticket.last_agent_message_at.is_(None))
        .order_by(Ticket.last_customer_message_at.asc())
        .limit(limit)
    )
    _ = now  # reserved for future "waiting for X minutes" logic
    return list((await session.scalars(statement)).all())
