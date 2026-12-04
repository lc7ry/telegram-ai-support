"""Service-layer behaviour: users, tickets, lifecycle, duplicates, feedback."""
from __future__ import annotations

from backend.services import tickets as tickets_service
from backend.services import users as users_service
from database.models import (
    AdminRole,
    MessageDirection,
    SenderType,
    TicketPriority,
    TicketStatus,
)
from database.session import session_scope


async def _create_user(telegram_id: int, name: str) -> int:
    async with session_scope() as session:
        user, _ = await users_service.get_or_create_user(
            session, telegram_id=telegram_id, first_name=name
        )
        return user.id


def test_user_create_is_idempotent(arun):
    async def _flow():
        async with session_scope() as session:
            user, created = await users_service.get_or_create_user(
                session, telegram_id=7000001, first_name="Alice"
            )
            assert created is True
            first_id = user.id

        async with session_scope() as session:
            same, created_again = await users_service.get_or_create_user(
                session, telegram_id=7000001, first_name="Alice"
            )
            assert created_again is False
            assert same.id == first_id

    arun(_flow())


def test_ticket_lifecycle(arun):
    async def _flow():
        user_id = await _create_user(7000002, "Bob")

        async with session_scope() as session:
            user = await users_service.get_user(session, user_id)
            ticket = await tickets_service.create_ticket(
                session,
                user,
                subject="Cannot login to my account",
                priority=TicketPriority.CRITICAL,
            )
            assert ticket.public_ref.startswith("TKT-")
            assert ticket.status == TicketStatus.OPEN
            assert ticket.is_urgent is True
            assert ticket.sla_due_at is not None
            ref, ticket_id = ticket.public_ref, ticket.id

        async with session_scope() as session:
            found = await tickets_service.get_ticket_by_ref(session, ref)
            assert found is not None and found.id == ticket_id
            await tickets_service.add_message(
                session,
                found,
                direction=MessageDirection.INBOUND,
                sender_type=SenderType.CUSTOMER,
                content="It still does not work",
                user_id=user_id,
            )
            await tickets_service.change_status(session, found, TicketStatus.ASSIGNED)
            assert found.status == TicketStatus.ASSIGNED

        async with session_scope() as session:
            ticket = await tickets_service.get_ticket(session, ticket_id)
            await tickets_service.close_ticket(session, ticket)
            assert ticket.status == TicketStatus.CLOSED
            feedback = await tickets_service.add_feedback(
                session, ticket, user_id=user_id, rating=5, comment="Great support"
            )
            assert feedback.rating == 5

        async with session_scope() as session:
            listed = await tickets_service.get_user_tickets(session, user_id, limit=10)
            assert any(t.public_ref == ref for t in listed)

    arun(_flow())


def test_feedback_is_idempotent_per_ticket(arun):
    async def _flow():
        user_id = await _create_user(7000003, "Carol")
        async with session_scope() as session:
            user = await users_service.get_user(session, user_id)
            ticket = await tickets_service.create_ticket(session, user, subject="Where is my refund?")
            tid = ticket.id
        async with session_scope() as session:
            ticket = await tickets_service.get_ticket(session, tid)
            first = await tickets_service.add_feedback(session, ticket, user_id=user_id, rating=2)
        async with session_scope() as session:
            ticket = await tickets_service.get_ticket(session, tid)
            second = await tickets_service.add_feedback(session, ticket, user_id=user_id, rating=4)
            assert second.id == first.id
            assert second.rating == 4

    arun(_flow())


def test_duplicate_detection(arun):
    async def _flow():
        user_id = await _create_user(7000004, "Dan")
        async with session_scope() as session:
            user = await users_service.get_user(session, user_id)
            await tickets_service.create_ticket(session, user, subject="my invoice is wrong")
        async with session_scope() as session:
            duplicate = await tickets_service.find_duplicate(
                session, user_id, "my invoice is wrong please"
            )
            assert duplicate is not None
            no_duplicate = await tickets_service.find_duplicate(
                session, user_id, "completely unrelated topic about bananas"
            )
            assert no_duplicate is None

    arun(_flow())


def test_ban_and_unban(arun):
    async def _flow():
        user_id = await _create_user(7000005, "Eve")
        async with session_scope() as session:
            user = await users_service.get_user(session, user_id)
            await users_service.ban_user(session, user, reason="spam")
            assert user.is_banned is True
        async with session_scope() as session:
            user = await users_service.get_user(session, user_id)
            await users_service.unban_user(session, user)
            assert user.is_banned is False

    arun(_flow())


def test_bootstrap_admin_exists_and_role_owner(arun):
    async def _flow():
        from sqlalchemy import select

        from database.models import Administrator

        async with session_scope() as session:
            admin = await session.scalar(
                select(Administrator).where(Administrator.username == "admin")
            )
            assert admin is not None
            assert admin.role == AdminRole.OWNER
            assert admin.is_active is True

    arun(_flow())
