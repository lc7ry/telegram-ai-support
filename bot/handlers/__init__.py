"""Bot routers, registered by :mod:`bot.main` in priority order.

Order matters: staff commands are matched first, then the customer menu flows,
then the free-text/media fallback last.
"""
from __future__ import annotations

from aiogram import Router

from bot.handlers import account_requests, admin, start, support, tickets, urgent


def all_routers() -> list[Router]:
    return [
        admin.router,
        start.router,
        support.router,
        account_requests.router,
        urgent.router,
        tickets.router,
    ]


__all__ = ["all_routers", "account_requests", "admin", "start", "support", "tickets", "urgent"]
