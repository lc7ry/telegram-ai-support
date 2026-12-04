"""Role-based access control.

Permissions are checked against an :class:`~database.models.AdminRole`. The
``OWNER`` role always holds every permission; other roles get an explicit set.
"""
from __future__ import annotations

from enum import Enum
from typing import Set

from database.models import AdminRole


class Permission(str, Enum):
    VIEW_DASHBOARD = "view_dashboard"
    VIEW_ANALYTICS = "view_analytics"
    MANAGE_TICKETS = "manage_tickets"
    REPLY_TICKETS = "reply_tickets"
    ASSIGN_TICKETS = "assign_tickets"
    CLOSE_TICKETS = "close_tickets"
    REOPEN_TICKETS = "reopen_tickets"
    ESCALATE_TICKETS = "escalate_tickets"
    MANAGE_CUSTOMERS = "manage_customers"
    BAN_CUSTOMERS = "ban_customers"
    BROADCAST = "broadcast"
    MANAGE_KNOWLEDGE_BASE = "manage_knowledge_base"
    MANAGE_AGENTS = "manage_agents"
    MANAGE_SETTINGS = "manage_settings"
    MANAGE_ADMINS = "manage_admins"
    VIEW_AUDIT_LOGS = "view_audit_logs"


_ALL: Set[Permission] = set(Permission)

_ADMIN_PERMISSIONS: Set[Permission] = _ALL - {Permission.MANAGE_ADMINS}

_AGENT_PERMISSIONS: Set[Permission] = {
    Permission.VIEW_DASHBOARD,
    Permission.VIEW_ANALYTICS,
    Permission.MANAGE_TICKETS,
    Permission.REPLY_TICKETS,
    Permission.CLOSE_TICKETS,
    Permission.REOPEN_TICKETS,
    Permission.ESCALATE_TICKETS,
    Permission.MANAGE_CUSTOMERS,
}

ROLE_PERMISSIONS: dict[AdminRole, Set[Permission]] = {
    AdminRole.OWNER: _ALL,
    AdminRole.ADMIN: _ADMIN_PERMISSIONS,
    AdminRole.AGENT: _AGENT_PERMISSIONS,
}


def permissions_for(role: AdminRole) -> Set[Permission]:
    if role == AdminRole.OWNER:
        return set(_ALL)
    return set(ROLE_PERMISSIONS.get(role, set()))


def has_permission(role: AdminRole, permission: Permission) -> bool:
    return permission in permissions_for(role)


def has_any(role: AdminRole, *permissions: Permission) -> bool:
    granted = permissions_for(role)
    return any(p in granted for p in permissions)


def has_all(role: AdminRole, *permissions: Permission) -> bool:
    granted = permissions_for(role)
    return all(p in granted for p in permissions)
