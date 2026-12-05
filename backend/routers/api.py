"""JSON REST API used by the dashboard (and any external client)."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.deps import enforce_csrf, get_db, require_permission
from backend.schemas import (
    AdministratorIn,
    AdministratorPatch,
    AgentIn,
    AgentPatch,
    AssignIn,
    BroadcastIn,
    CustomerActionIn,
    EscalateIn,
    KnowledgeBaseIn,
    KnowledgeBasePatch,
    NotesIn,
    ReplyIn,
    SettingsBulkIn,
    StatusIn,
    TicketCreateIn,
)
from backend.serializers import (
    admin_brief,
    agent_brief,
    audit_dict,
    iso,
    kb_entry,
    message_dict,
    setting_dict,
    ticket_brief,
    ticket_detail,
    user_full,
)
from backend.services import agents as agents_service
from backend.services import analytics, audit, notifications, settings_service, tickets, users
from backend.services.rbac import Permission
from backend.websocket import broadcast_event
from bot.i18n import normalize_lang, t
from database.models import (
    Administrator,
    AdminRole,
    KnowledgeBaseEntry,
    MessageDirection,
    NotificationType,
    SenderType,
    TicketCategory,
    TicketPriority,
    TicketSource,
    TicketStatus,
)

router = APIRouter(prefix="/api")


def _priority(value: str) -> TicketPriority:
    try:
        return TicketPriority(value)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid priority: {value}")


def _status(value: str) -> TicketStatus:
    try:
        return TicketStatus(value)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid status: {value}")


def _role(value: str) -> AdminRole:
    try:
        return AdminRole(value)
    except ValueError:
        raise HTTPException(status_code=422, detail=f"Invalid role: {value}")


async def _load_or_404(session: AsyncSession, ticket_id: int):
    ticket = await tickets.load_ticket(session, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


# ───────────────────────────────────────────────────────────── meta
@router.get("/me")
async def me(admin: Administrator = Depends(require_permission(Permission.VIEW_DASHBOARD))):
    return admin_brief(admin)


@router.get("/overview")
async def overview(
    admin: Administrator = Depends(require_permission(Permission.VIEW_DASHBOARD)),
    session: AsyncSession = Depends(get_db),
):
    return await analytics.overview(session)


@router.get("/analytics")
async def analytics_endpoint(
    days: int = Query(14, ge=1, le=90),
    admin: Administrator = Depends(require_permission(Permission.VIEW_ANALYTICS)),
    session: AsyncSession = Depends(get_db),
):
    return await analytics.dashboard_payload(session, days=days)


@router.get("/lookups")
async def lookups(
    admin: Administrator = Depends(require_permission(Permission.VIEW_DASHBOARD)),
    session: AsyncSession = Depends(get_db),
):
    categories = (
        await session.scalars(select(TicketCategory).order_by(TicketCategory.sort_order.asc()))
    ).all()
    return {
        "categories": [{"id": c.id, "name": c.name, "slug": c.slug} for c in categories],
        "statuses": [s.value for s in TicketStatus],
        "priorities": [p.value for p in TicketPriority],
        "languages": ["en", "ar", "ckb"],
    }


# ───────────────────────────────────────────────────────────── tickets
@router.get("/tickets")
async def list_tickets_endpoint(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    is_urgent: Optional[bool] = None,
    active_only: bool = False,
    search: str = "",
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    order: str = "newest",
    admin: Administrator = Depends(require_permission(Permission.MANAGE_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    filters = {
        "status": _status(status) if status else None,
        "priority": _priority(priority) if priority else None,
        "is_urgent": is_urgent,
        "active_only": active_only,
        "search": search or None,
    }
    items = await tickets.list_tickets(
        session, limit=per_page, offset=(page - 1) * per_page, order=order, **filters
    )
    total = await tickets.count_tickets(session, **filters)
    return {
        "items": [ticket_brief(t) for t in items],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": max(1, (total + per_page - 1) // per_page),
    }


@router.post("/tickets", dependencies=[Depends(enforce_csrf)])
async def create_ticket_endpoint(
    payload: TicketCreateIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    if payload.user_id is None:
        raise HTTPException(status_code=422, detail="user_id is required")
    user = await users.get_user(session, payload.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    ticket = await tickets.create_ticket(
        session,
        user,
        subject=payload.subject,
        priority=_priority(payload.priority),
        is_urgent=payload.priority in {"critical", "high"},
        category_slug=payload.category_slug,
        source=TicketSource.DASHBOARD,
        channel="dashboard",
    )
    if payload.message:
        await tickets.add_message(
            session,
            ticket,
            direction=MessageDirection.INBOUND,
            sender_type=SenderType.CUSTOMER,
            content=payload.message,
            user_id=user.id,
        )
    await audit.log_action(
        session,
        action="ticket.create",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="ticket",
        entity_id=ticket.id,
    )
    await broadcast_event("ticket.created", {"ticket_id": ticket.id})
    return ticket_detail(ticket)


@router.get("/tickets/{ticket_id}")
async def get_ticket_endpoint(
    ticket_id: int,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    ticket = await _load_or_404(session, ticket_id)
    messages = await tickets.list_messages(session, ticket.id)
    data = ticket_detail(ticket, messages)
    data["assignment_history"] = [
        {
            "assigned_agent_id": a.assigned_agent_id,
            "assigned_admin_id": a.assigned_admin_id,
            "assigned_by_admin_id": a.assigned_by_admin_id,
            "note": a.note,
            "created_at": iso(a.created_at),
        }
        for a in ticket.assignments
    ]
    data["status_history"] = [
        {
            "from_status": h.from_status,
            "to_status": h.to_status,
            "note": h.note,
            "created_at": iso(h.created_at),
        }
        for h in ticket.status_history
    ]
    return data


@router.post("/tickets/{ticket_id}/reply", dependencies=[Depends(enforce_csrf)])
async def reply_endpoint(
    ticket_id: int,
    payload: ReplyIn,
    admin: Administrator = Depends(require_permission(Permission.REPLY_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    ticket = await _load_or_404(session, ticket_id)
    message = await tickets.add_message(
        session,
        ticket,
        direction=MessageDirection.INTERNAL if payload.internal else MessageDirection.OUTBOUND,
        sender_type=SenderType.ADMIN,
        content=payload.content,
        admin_id=admin.id,
    )
    if not payload.internal:
        await notifications.notify_customer(
            session,
            type=NotificationType.AGENT_REPLY,
            title=f"Reply on ticket {ticket.public_ref}",
            body=payload.content,
            user_id=ticket.user_id,
            ticket_id=ticket.id,
        )
        if ticket.status in {TicketStatus.OPEN, TicketStatus.PENDING}:
            await tickets.set_waiting_customer(session, ticket, admin_id=admin.id)
    await audit.log_action(
        session,
        action="ticket.note" if payload.internal else "ticket.reply",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="ticket",
        entity_id=ticket.id,
    )
    await broadcast_event(
        "ticket.message", {"ticket_id": ticket.id, "message": message_dict(message)}
    )
    return {"ok": True, "message": message_dict(message), "status": ticket.status.value}


@router.post("/tickets/{ticket_id}/status", dependencies=[Depends(enforce_csrf)])
async def status_endpoint(
    ticket_id: int,
    payload: StatusIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    ticket = await _load_or_404(session, ticket_id)
    target = _status(payload.status)
    previous_status = ticket.status
    await tickets.change_status(session, ticket, target, admin_id=admin.id, note=payload.note)
    if target != previous_status:
        customer = await users.get_user(session, ticket.user_id)
        if customer is not None and not customer.is_blocked_bot:
            customer_lang = normalize_lang(customer.language)
            await notifications.notify_customer(
                session,
                type=NotificationType.AGENT_REPLY,
                title=f"Ticket status updated {ticket.public_ref}",
                body=t(
                    "ticket_status_notice", customer_lang,
                    ref=ticket.public_ref, subject=ticket.subject,
                    status=t(f"status_{target.value}", customer_lang),
                ),
                user_id=customer.id,
                ticket_id=ticket.id,
            )
    if target in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
        await notifications.notify_customer(
            session,
            type=NotificationType.FEEDBACK_REQUEST,
            title="How did we do?",
            body=ticket.public_ref,
            user_id=ticket.user_id,
            ticket_id=ticket.id,
        )
    await audit.log_action(
        session,
        action=f"ticket.{target.value}",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="ticket",
        entity_id=ticket.id,
        extra={"note": payload.note},
    )
    await broadcast_event("ticket.updated", {"ticket_id": ticket.id, "status": target.value})
    return {"ok": True, "status": target.value}


@router.post("/tickets/{ticket_id}/assign", dependencies=[Depends(enforce_csrf)])
async def assign_endpoint(
    ticket_id: int,
    payload: AssignIn,
    admin: Administrator = Depends(require_permission(Permission.ASSIGN_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    ticket = await _load_or_404(session, ticket_id)
    await tickets.assign_ticket(
        session,
        ticket,
        agent_id=payload.agent_id,
        admin_id=payload.admin_id,
        assigned_by_admin_id=admin.id,
        note=payload.note,
    )
    customer = await users.get_user(session, ticket.user_id)
    if (payload.agent_id is not None or payload.admin_id is not None) and customer is not None and not customer.is_blocked_bot:
        customer_lang = normalize_lang(customer.language)
        await notifications.notify_customer(
            session,
            type=NotificationType.AGENT_REPLY,
            title=f"Ticket assigned {ticket.public_ref}",
            body=t(
                "ticket_status_notice", customer_lang,
                ref=ticket.public_ref, subject=ticket.subject,
                status=t("status_assigned", customer_lang),
            ),
            user_id=customer.id,
            ticket_id=ticket.id,
        )
    await audit.log_action(
        session,
        action="ticket.assign",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="ticket",
        entity_id=ticket.id,
        extra={"agent_id": payload.agent_id, "admin_id": payload.admin_id},
    )
    await broadcast_event("ticket.updated", {"ticket_id": ticket.id})
    return {"ok": True, "assigned_agent_id": ticket.assigned_agent_id}


@router.post("/tickets/{ticket_id}/escalate", dependencies=[Depends(enforce_csrf)])
async def escalate_endpoint(
    ticket_id: int,
    payload: EscalateIn,
    admin: Administrator = Depends(require_permission(Permission.ESCALATE_TICKETS)),
    session: AsyncSession = Depends(get_db),
):
    ticket = await _load_or_404(session, ticket_id)
    await tickets.escalate_ticket(
        session, ticket, reason=payload.reason, admin_id=admin.id, to_critical=payload.to_critical
    )
    await audit.log_action(
        session,
        action="ticket.escalate",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="ticket",
        entity_id=ticket.id,
        extra={"reason": payload.reason},
    )
    await broadcast_event("ticket.escalated", {"ticket_id": ticket.id})
    return {"ok": True, "is_escalated": ticket.is_escalated, "priority": ticket.priority.value}


# ───────────────────────────────────────────────────────────── customers
@router.get("/customers")
async def list_customers_endpoint(
    search: str = "",
    banned: Optional[bool] = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=1, le=100),
    admin: Administrator = Depends(require_permission(Permission.MANAGE_CUSTOMERS)),
    session: AsyncSession = Depends(get_db),
):
    items = await users.list_users(
        session, search=search or None, banned=banned, limit=per_page, offset=(page - 1) * per_page
    )
    total = await users.count_users(session, banned=banned)
    return {
        "items": [user_full(u) for u in items],
        "total": total,
        "page": page,
        "pages": max(1, (total + per_page - 1) // per_page),
    }


@router.get("/customers/{user_id}")
async def get_customer_endpoint(
    user_id: int,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_CUSTOMERS)),
    session: AsyncSession = Depends(get_db),
):
    user = await users.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    data = user_full(user)
    history = await tickets.get_user_tickets(session, user_id, limit=50)
    data["tickets"] = [ticket_brief(t) for t in history]
    return data


@router.post("/customers/{user_id}/ban", dependencies=[Depends(enforce_csrf)])
async def ban_customer_endpoint(
    user_id: int,
    payload: CustomerActionIn,
    admin: Administrator = Depends(require_permission(Permission.BAN_CUSTOMERS)),
    session: AsyncSession = Depends(get_db),
):
    user = await users.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    await users.ban_user(session, user, payload.reason)
    await audit.log_action(
        session,
        action="user.ban",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="user",
        entity_id=user.id,
        extra={"reason": payload.reason},
    )
    return {"ok": True, "is_banned": True}


@router.post("/customers/{user_id}/unban", dependencies=[Depends(enforce_csrf)])
async def unban_customer_endpoint(
    user_id: int,
    admin: Administrator = Depends(require_permission(Permission.BAN_CUSTOMERS)),
    session: AsyncSession = Depends(get_db),
):
    user = await users.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    await users.unban_user(session, user)
    await audit.log_action(
        session,
        action="user.unban",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="user",
        entity_id=user.id,
    )
    return {"ok": True, "is_banned": False}


@router.post("/customers/{user_id}/notes", dependencies=[Depends(enforce_csrf)])
async def customer_notes_endpoint(
    user_id: int,
    payload: NotesIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_CUSTOMERS)),
    session: AsyncSession = Depends(get_db),
):
    user = await users.get_user(session, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    await users.set_internal_notes(session, user, payload.notes)
    await session.flush()
    return {"ok": True}


# ───────────────────────────────────────────────────────────── knowledge base
@router.get("/kb")
async def list_kb_endpoint(
    search: str = "",
    admin: Administrator = Depends(require_permission(Permission.MANAGE_KNOWLEDGE_BASE)),
    session: AsyncSession = Depends(get_db),
):
    statement = select(KnowledgeBaseEntry).order_by(KnowledgeBaseEntry.id.desc()).limit(500)
    if search:
        statement = statement.where(KnowledgeBaseEntry.question.ilike(f"%{search}%"))
    rows = (await session.scalars(statement)).all()
    return {"items": [kb_entry(e) for e in rows]}


@router.post("/kb", dependencies=[Depends(enforce_csrf)])
async def create_kb_endpoint(
    payload: KnowledgeBaseIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_KNOWLEDGE_BASE)),
    session: AsyncSession = Depends(get_db),
):
    entry = KnowledgeBaseEntry(
        question=payload.question,
        answer=payload.answer,
        category_id=payload.category_id,
        tags=payload.tags,
        language=payload.language,
        weight=payload.weight,
        is_active=payload.is_active,
        created_by_admin_id=admin.id,
    )
    session.add(entry)
    await session.flush()
    await audit.log_action(
        session,
        action="kb.create",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="knowledge_base",
        entity_id=entry.id,
    )
    return kb_entry(entry)


@router.patch("/kb/{entry_id}", dependencies=[Depends(enforce_csrf)])
async def update_kb_endpoint(
    entry_id: int,
    payload: KnowledgeBasePatch,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_KNOWLEDGE_BASE)),
    session: AsyncSession = Depends(get_db),
):
    entry = await session.get(KnowledgeBaseEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)
    await session.flush()
    await audit.log_action(
        session,
        action="kb.update",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="knowledge_base",
        entity_id=entry.id,
    )
    return kb_entry(entry)


@router.delete("/kb/{entry_id}", dependencies=[Depends(enforce_csrf)])
async def delete_kb_endpoint(
    entry_id: int,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_KNOWLEDGE_BASE)),
    session: AsyncSession = Depends(get_db),
):
    entry = await session.get(KnowledgeBaseEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    await session.delete(entry)
    await audit.log_action(
        session,
        action="kb.delete",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="knowledge_base",
        entity_id=entry_id,
    )
    return {"ok": True}


# ───────────────────────────────────────────────────────────── settings
@router.get("/settings")
async def get_settings_endpoint(
    admin: Administrator = Depends(require_permission(Permission.MANAGE_SETTINGS)),
    session: AsyncSession = Depends(get_db),
):
    rows = await settings_service.all_settings(session)
    return {"items": [setting_dict(s) for s in rows]}


@router.put("/settings", dependencies=[Depends(enforce_csrf)])
async def update_settings_endpoint(
    payload: SettingsBulkIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_SETTINGS)),
    session: AsyncSession = Depends(get_db),
):
    for key, value in payload.values.items():
        await settings_service.set_setting(session, key, value, updated_by_admin_id=admin.id)
    await audit.log_action(
        session,
        action="settings.update",
        actor_type="admin",
        actor_id=admin.id,
        extra={"keys": list(payload.values.keys())},
    )
    return {"ok": True, "updated": list(payload.values.keys())}


# ───────────────────────────────────────────────────────────── agents
@router.get("/agents")
async def list_agents_endpoint(
    admin: Administrator = Depends(require_permission(Permission.MANAGE_AGENTS)),
    session: AsyncSession = Depends(get_db),
):
    rows = await agents_service.list_agents(session, active_only=False)
    loads = await agents_service.agent_open_counts(session)
    return {"items": [{**agent_brief(a), "open_tickets": loads.get(a.id, 0)} for a in rows]}


@router.post("/agents", dependencies=[Depends(enforce_csrf)])
async def create_agent_endpoint(
    payload: AgentIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_AGENTS)),
    session: AsyncSession = Depends(get_db),
):
    from database.models import SupportAgent

    agent = SupportAgent(
        name=payload.name,
        telegram_id=payload.telegram_id,
        username=payload.username,
        max_concurrent=payload.max_concurrent,
        is_active=payload.is_active,
        is_available=payload.is_available,
    )
    session.add(agent)
    await session.flush()
    await audit.log_action(
        session,
        action="agent.create",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="support_agent",
        entity_id=agent.id,
    )
    return agent_brief(agent)


@router.patch("/agents/{agent_id}", dependencies=[Depends(enforce_csrf)])
async def update_agent_endpoint(
    agent_id: int,
    payload: AgentPatch,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_AGENTS)),
    session: AsyncSession = Depends(get_db),
):
    agent = await agents_service.get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(agent, field, value)
    await session.flush()
    return agent_brief(agent)


@router.delete("/agents/{agent_id}", dependencies=[Depends(enforce_csrf)])
async def deactivate_agent_endpoint(
    agent_id: int,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_AGENTS)),
    session: AsyncSession = Depends(get_db),
):
    agent = await agents_service.get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    await agents_service.set_agent_active(session, agent, False)
    return {"ok": True}


# ───────────────────────────────────────────────────────────── administrators
@router.get("/admins")
async def list_admins_endpoint(
    admin: Administrator = Depends(require_permission(Permission.MANAGE_ADMINS)),
    session: AsyncSession = Depends(get_db),
):
    rows = await agents_service.list_administrators(session)
    return {"items": [admin_brief(a) for a in rows]}


@router.post("/admins", dependencies=[Depends(enforce_csrf)])
async def create_admin_endpoint(
    payload: AdministratorIn,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_ADMINS)),
    session: AsyncSession = Depends(get_db),
):
    if await agents_service.get_admin_by_username(session, payload.username):
        raise HTTPException(status_code=409, detail="Username already exists")
    created = await agents_service.create_administrator(
        session,
        username=payload.username,
        password=payload.password,
        email=payload.email,
        full_name=payload.full_name,
        role=_role(payload.role),
        is_active=payload.is_active,
    )
    await audit.log_action(
        session,
        action="admin.create",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="administrator",
        entity_id=created.id,
    )
    return admin_brief(created)


@router.patch("/admins/{admin_id}", dependencies=[Depends(enforce_csrf)])
async def update_admin_endpoint(
    admin_id: int,
    payload: AdministratorPatch,
    admin: Administrator = Depends(require_permission(Permission.MANAGE_ADMINS)),
    session: AsyncSession = Depends(get_db),
):
    target = await agents_service.get_administrator(session, admin_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Administrator not found")
    if payload.password:
        await agents_service.set_admin_password(session, target, payload.password)
    if payload.role:
        await agents_service.set_admin_role(session, target, _role(payload.role))
    if payload.is_active is not None:
        await agents_service.set_admin_active(session, target, payload.is_active)
    if payload.email is not None:
        target.email = payload.email
    if payload.full_name is not None:
        target.full_name = payload.full_name
    await session.flush()
    return admin_brief(target)


# ───────────────────────────────────────────────────────────── audit
@router.get("/audit")
async def audit_endpoint(
    limit: int = Query(100, ge=1, le=500),
    admin: Administrator = Depends(require_permission(Permission.VIEW_AUDIT_LOGS)),
    session: AsyncSession = Depends(get_db),
):
    rows = await audit.recent_logs(session, limit=limit)
    return {"items": [audit_dict(r) for r in rows]}


# ───────────────────────────────────────────────────────────── broadcast
@router.post("/broadcast", dependencies=[Depends(enforce_csrf)])
async def broadcast_endpoint(
    payload: BroadcastIn,
    admin: Administrator = Depends(require_permission(Permission.BROADCAST)),
    session: AsyncSession = Depends(get_db),
):
    recipients = await users.list_users(session, banned=False, limit=10000, offset=0)
    created = 0
    for user in recipients:
        await notifications.notify_customer(
            session,
            type=NotificationType.BROADCAST,
            title="Broadcast",
            body=payload.message,
            user_id=user.id,
        )
        created += 1
    await audit.log_action(
        session,
        action="broadcast.send",
        actor_type="admin",
        actor_id=admin.id,
        extra={"recipients": created},
    )
    return {"ok": True, "recipients": created}


__all__ = ["router"]
