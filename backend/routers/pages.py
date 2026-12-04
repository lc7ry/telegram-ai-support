"""Server-rendered dashboard pages (HTML)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.deps import get_db, require_admin_page, session_csrf
from backend.serializers import ticket_brief
from backend.services import agents as agents_service
from backend.services import analytics, audit, settings_service, tickets, users
from backend.services.rbac import Permission, has_permission
from backend.templating import render
from config.settings import settings
from database.models import (
    Administrator,
    KnowledgeBaseEntry,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)

router = APIRouter()


def _enum_or_none(enum_cls, value: Optional[str]):
    if not value:
        return None
    try:
        return enum_cls(value)
    except ValueError:
        return None


def _can(admin: Administrator, name: str) -> bool:
    try:
        return has_permission(admin.role, Permission(name))
    except ValueError:
        return False


def _ctx(request: Request, admin: Administrator, active: str) -> dict:
    return {
        "admin": admin,
        "csrf": session_csrf(request) or "",
        "active": active,
        "app_name": settings.app_name,
        "can": lambda name: _can(admin, name),
    }


@router.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/dashboard", status_code=307)


@router.get("/dashboard", response_class=HTMLResponse)
async def overview(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    data = await analytics.dashboard_payload(session, days=14)
    context = _ctx(request, admin, "overview")
    context["data"] = data
    return render(request, "overview.html", context)


@router.get("/dashboard/tickets", response_class=HTMLResponse)
async def tickets_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
    status: Optional[str] = None,
    priority: Optional[str] = None,
    search: str = "",
    page: int = 1,
    per_page: int = 20,
    order: str = "newest",
) -> HTMLResponse:
    page = max(1, page)
    per_page = max(5, min(per_page, 100))
    filters = {
        "status": _enum_or_none(TicketStatus, status),
        "priority": _enum_or_none(TicketPriority, priority),
        "search": search or None,
    }
    items = await tickets.list_tickets(
        session, limit=per_page, offset=(page - 1) * per_page, order=order, **filters
    )
    total = await tickets.count_tickets(session, **filters)
    pages = max(1, (total + per_page - 1) // per_page)

    context = _ctx(request, admin, "tickets")
    context.update(
        {
            "tickets": [ticket_brief(t) for t in items],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": pages,
            "order": order,
            "filters": {"status": status or "", "priority": priority or "", "search": search},
            "statuses": [s.value for s in TicketStatus],
            "priorities": [p.value for p in TicketPriority],
        }
    )
    return render(request, "tickets.html", context)


@router.get("/dashboard/tickets/{ticket_id}", response_class=HTMLResponse)
async def ticket_detail_page(
    ticket_id: int,
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    ticket = await tickets.load_ticket(session, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    messages = await tickets.list_messages(session, ticket.id)
    agents = await agents_service.list_agents(session, active_only=False)
    categories = (
        await session.scalars(select(TicketCategory).order_by(TicketCategory.sort_order.asc()))
    ).all()

    context = _ctx(request, admin, "tickets")
    context.update(
        {
            "ticket": ticket_brief(ticket),
            "messages": messages,
            "agents": [{"id": a.id, "name": a.name} for a in agents],
            "categories": [{"id": c.id, "name": c.name} for c in categories],
            "statuses": [s.value for s in TicketStatus],
        }
    )
    return render(request, "ticket_detail.html", context)


@router.get("/dashboard/customers", response_class=HTMLResponse)
async def customers_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
    search: str = "",
    banned: Optional[str] = None,
    page: int = 1,
    per_page: int = 25,
) -> HTMLResponse:
    page = max(1, page)
    per_page = max(5, min(per_page, 100))
    banned_filter = None if banned in (None, "", "all") else banned in ("1", "true", "yes")
    items = await users.list_users(
        session,
        search=search or None,
        banned=banned_filter,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total = await users.count_users(session, banned=banned_filter)
    pages = max(1, (total + per_page - 1) // per_page)

    context = _ctx(request, admin, "customers")
    context.update(
        {
            "customers": items,
            "total": total,
            "page": page,
            "pages": pages,
            "per_page": per_page,
            "search": search,
            "banned": banned or "all",
        }
    )
    return render(request, "customers.html", context)


@router.get("/dashboard/analytics", response_class=HTMLResponse)
async def analytics_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
    days: int = 30,
) -> HTMLResponse:
    days = max(7, min(days, 90))
    data = await analytics.dashboard_payload(session, days=days)
    context = _ctx(request, admin, "analytics")
    context.update({"data": data, "days": days})
    return render(request, "analytics.html", context)


@router.get("/dashboard/knowledge-base", response_class=HTMLResponse)
async def knowledge_base_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    entries = (
        await session.scalars(
            select(KnowledgeBaseEntry).order_by(KnowledgeBaseEntry.id.desc()).limit(500)
        )
    ).all()
    categories = (
        await session.scalars(select(TicketCategory).order_by(TicketCategory.sort_order.asc()))
    ).all()
    context = _ctx(request, admin, "knowledge-base")
    context.update(
        {
            "entries": entries,
            "categories": [{"id": c.id, "name": c.name} for c in categories],
        }
    )
    return render(request, "knowledge_base.html", context)


@router.get("/dashboard/settings", response_class=HTMLResponse)
async def settings_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    rows = await settings_service.all_settings(session)
    hours = await settings_service.support_hours_config(session)
    context = _ctx(request, admin, "settings")
    context.update(
        {
            "settings_rows": rows,
            "hours": hours,
            "config": {
                "ai_provider": settings.ai_provider,
                "ai_enabled": settings.ai_enabled,
                "app_env": settings.app_env,
            },
        }
    )
    return render(request, "settings.html", context)


@router.get("/dashboard/agents", response_class=HTMLResponse)
async def agents_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    agent_rows = await agents_service.list_agents(session, active_only=False)
    admin_rows = await agents_service.list_administrators(session)
    context = _ctx(request, admin, "agents")
    context.update({"agents": agent_rows, "administrators": admin_rows})
    return render(request, "agents.html", context)


@router.get("/dashboard/audit", response_class=HTMLResponse)
async def audit_page(
    request: Request,
    admin: Administrator = Depends(require_admin_page),
    session: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    if not has_permission(admin.role, Permission.VIEW_AUDIT_LOGS):
        raise HTTPException(status_code=403, detail="Forbidden")
    logs = await audit.recent_logs(session, limit=200)
    context = _ctx(request, admin, "audit")
    context.update({"logs": logs})
    return render(request, "audit.html", context)


__all__ = ["router"]
