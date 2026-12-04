"""Create tables + seed default data.

Usage:
    python -m database.create_tables      # create tables (dev) and seed defaults
"""
from __future__ import annotations

import asyncio

from sqlalchemy import select

from config.settings import settings
from database.base import Base
from database.models import (
    Administrator,
    AdminRole,
    SystemSetting,
    TicketCategory,
)
from database.session import engine, session_scope

DEFAULT_CATEGORIES = [
    ("General", "general", "Questions that do not fit any other category.", 0),
    ("Account", "account", "Login, registration and account access.", 1),
    ("Billing", "billing", "Payments, invoices and refunds.", 2),
    ("Technical", "technical", "Errors, bugs and technical guidance.", 3),
    ("Urgent", "urgent", "Critical incidents requiring immediate attention.", 4),
    ("Feedback", "feedback", "Suggestions and general feedback.", 5),
]

DEFAULT_SETTINGS = [
    ("support_hours_start", str(settings.support_hours_start), "int", "Working hours start", False),
    ("support_hours_end", str(settings.support_hours_end), "int", "Working hours end", False),
    ("support_timezone", settings.support_timezone, "string", "Support timezone", True),
    ("auto_ack", "true", "bool", "Send an automatic acknowledgement", False),
    ("ai_answers_enabled", "true", "bool", "Allow AI to answer from the knowledge base", False),
    ("welcome_message", "How can we help you today?", "string", "Bot welcome message", True),
]


async def create_schema() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_defaults() -> None:
    async with session_scope() as session:
        # Categories
        for name, slug, description, order in DEFAULT_CATEGORIES:
            exists = await session.scalar(select(TicketCategory).where(TicketCategory.slug == slug))
            if not exists:
                session.add(
                    TicketCategory(name=name, slug=slug, description=description, sort_order=order)
                )

        # Settings
        for key, value, vtype, description, public in DEFAULT_SETTINGS:
            exists = await session.scalar(select(SystemSetting).where(SystemSetting.key == key))
            if not exists:
                session.add(
                    SystemSetting(
                        key=key,
                        value=value,
                        value_type=vtype,
                        description=description,
                        is_public=public,
                    )
                )

        # Bootstrap administrator (only if none exists)
        has_admin = await session.scalar(select(Administrator.id).limit(1))
        if not has_admin:
            from backend.services.security import hash_password  # local import: avoids cycle

            session.add(
                Administrator(
                    username=settings.bootstrap_admin_username,
                    email=settings.bootstrap_admin_email,
                    full_name="Bootstrap Administrator",
                    password_hash=hash_password(settings.bootstrap_admin_password),
                    role=AdminRole.OWNER,
                    is_active=True,
                )
            )


async def init_database(create: bool = True) -> None:
    if create:
        await create_schema()
    await seed_defaults()


def main() -> None:
    asyncio.run(init_database())


if __name__ == "__main__":
    main()
