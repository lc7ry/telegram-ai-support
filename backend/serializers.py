"""Convert ORM objects into JSON-safe dictionaries for the API and templates."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional, Sequence


def iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def user_brief(user) -> Optional[Dict[str, Any]]:
    if user is None:
        return None
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "name": user.display_name,
        "username": user.username,
        "language": user.language,
        "is_banned": user.is_banned,
    }


def user_full(user) -> Dict[str, Any]:
    return {
        "id": user.id,
        "telegram_id": user.telegram_id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "name": user.display_name,
        "language": user.language,
        "is_banned": user.is_banned,
        "ban_reason": user.ban_reason,
        "message_count": user.message_count,
        "internal_notes": user.internal_notes,
        "first_seen_at": iso(user.first_seen_at),
        "last_seen_at": iso(user.last_seen_at),
    }


def agent_brief(agent) -> Optional[Dict[str, Any]]:
    if agent is None:
        return None
    return {
        "id": agent.id,
        "name": agent.name,
        "telegram_id": agent.telegram_id,
        "is_available": agent.is_available,
        "is_active": agent.is_active,
        "max_concurrent": agent.max_concurrent,
    }


def admin_brief(admin) -> Optional[Dict[str, Any]]:
    if admin is None:
        return None
    return {
        "id": admin.id,
        "username": admin.username,
        "full_name": admin.full_name,
        "email": admin.email,
        "role": admin.role.value if hasattr(admin.role, "value") else str(admin.role),
        "is_active": admin.is_active,
        "last_login_at": iso(admin.last_login_at),
    }


def category_brief(category) -> Optional[Dict[str, Any]]:
    if category is None:
        return None
    return {"id": category.id, "name": category.name, "slug": category.slug}


def message_dict(message) -> Dict[str, Any]:
    return {
        "id": message.id,
        "direction": message.direction.value if hasattr(message.direction, "value") else str(message.direction),
        "sender_type": message.sender_type.value if hasattr(message.sender_type, "value") else str(message.sender_type),
        "content": message.content,
        "content_type": message.content_type.value if hasattr(message.content_type, "value") else str(message.content_type),
        "file_id": message.file_id,
        "caption": message.caption,
        "ai_confidence": message.ai_confidence,
        "ai_sources": message.ai_sources,
        "is_read": message.is_read,
        "created_at": iso(message.created_at),
    }


def ticket_brief(ticket) -> Dict[str, Any]:
    return {
        "id": ticket.id,
        "public_ref": ticket.public_ref,
        "subject": ticket.subject,
        "status": ticket.status.value if hasattr(ticket.status, "value") else str(ticket.status),
        "priority": ticket.priority.value if hasattr(ticket.priority, "value") else str(ticket.priority),
        "is_urgent": ticket.is_urgent,
        "is_escalated": ticket.is_escalated,
        "language": ticket.language,
        "created_at": iso(ticket.created_at),
        "updated_at": iso(ticket.updated_at),
        "last_customer_message_at": iso(ticket.last_customer_message_at),
        "last_agent_message_at": iso(ticket.last_agent_message_at),
        "first_response_at": iso(ticket.first_response_at),
        "sla_due_at": iso(ticket.sla_due_at),
        "resolved_at": iso(ticket.resolved_at),
        "closed_at": iso(ticket.closed_at),
        "ai_confidence": ticket.ai_confidence,
        "ai_summary": ticket.ai_summary,
        "user": user_brief(ticket.user),
        "category": category_brief(ticket.category),
        "assigned_agent": agent_brief(getattr(ticket, "assigned_agent", None)),
    }


def ticket_detail(ticket, messages: Optional[Sequence] = None) -> Dict[str, Any]:
    data = ticket_brief(ticket)
    data["urgency_reason"] = ticket.urgency_reason
    data["source"] = ticket.source.value if hasattr(ticket.source, "value") else str(ticket.source)
    data["channel"] = ticket.channel
    data["assigned_admin_id"] = ticket.assigned_admin_id
    data["duplicate_of_id"] = ticket.duplicate_of_id
    data["messages"] = [message_dict(m) for m in (messages or [])]
    return data


def kb_entry(entry) -> Dict[str, Any]:
    return {
        "id": entry.id,
        "question": entry.question,
        "answer": entry.answer,
        "category_id": entry.category_id,
        "tags": entry.tags,
        "language": entry.language,
        "weight": entry.weight,
        "is_active": entry.is_active,
        "usage_count": entry.usage_count,
        "created_at": iso(entry.created_at),
    }


def setting_dict(setting) -> Dict[str, Any]:
    return {
        "id": setting.id,
        "key": setting.key,
        "value": setting.value,
        "value_type": setting.value_type,
        "description": setting.description,
        "is_public": setting.is_public,
    }


def audit_dict(entry) -> Dict[str, Any]:
    return {
        "id": entry.id,
        "actor_type": entry.actor_type,
        "actor_id": entry.actor_id,
        "action": entry.action,
        "entity_type": entry.entity_type,
        "entity_id": entry.entity_id,
        "extra": entry.extra,
        "ip_address": entry.ip_address,
        "created_at": iso(entry.created_at),
    }
