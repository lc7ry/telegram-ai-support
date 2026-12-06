"""Bot routers, registered by :mod:`bot.main` in priority order.

Order matters: staff commands are matched first, then the customer menu flows,
then the free-text/media fallback last.
"""
from __future__ import annotations

from aiogram import Router

from bot.handlers import account_requests, admin, diagnostic, start, tickets, urgent


def all_routers() -> list[Router]:
    return [
        diagnostic.router,
        admin.router,
        start.router,
        urgent.router,
        account_requests.router,
        tickets.router,
    ]


__all__ = ["all_routers", "account_requests", "admin", "diagnostic", "start", "tickets", "urgent"]
