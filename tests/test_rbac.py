"""Role-based access control matrix."""
from __future__ import annotations

from backend.services.rbac import (
    Permission,
    has_all,
    has_any,
    has_permission,
    permissions_for,
)
from database.models import AdminRole


def test_owner_holds_every_permission():
    for permission in Permission:
        assert has_permission(AdminRole.OWNER, permission), permission


def test_admin_cannot_manage_admins():
    assert has_permission(AdminRole.ADMIN, Permission.BROADCAST) is True
    assert has_permission(AdminRole.ADMIN, Permission.MANAGE_SETTINGS) is True
    assert has_permission(AdminRole.ADMIN, Permission.MANAGE_ADMINS) is False


def test_agent_is_limited_to_ticket_work():
    assert has_permission(AdminRole.AGENT, Permission.REPLY_TICKETS) is True
    assert has_permission(AdminRole.AGENT, Permission.MANAGE_TICKETS) is True
    assert has_permission(AdminRole.AGENT, Permission.BAN_CUSTOMERS) is False
    assert has_permission(AdminRole.AGENT, Permission.BROADCAST) is False
    assert has_permission(AdminRole.AGENT, Permission.MANAGE_KNOWLEDGE_BASE) is False
    assert has_permission(AdminRole.AGENT, Permission.MANAGE_ADMINS) is False


def test_helpers_has_any_and_has_all():
    assert has_any(AdminRole.AGENT, Permission.BAN_CUSTOMERS, Permission.REPLY_TICKETS) is True
    assert has_all(AdminRole.AGENT, Permission.BAN_CUSTOMERS, Permission.REPLY_TICKETS) is False
    assert has_all(AdminRole.AGENT, Permission.REPLY_TICKETS, Permission.MANAGE_TICKETS) is True


def test_permissions_for_returns_a_copy():
    granted = permissions_for(AdminRole.AGENT)
    granted.add(Permission.MANAGE_ADMINS)
    assert has_permission(AdminRole.AGENT, Permission.MANAGE_ADMINS) is False
