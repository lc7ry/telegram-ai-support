"""SQLAlchemy ORM models — the full support-system schema.

Tables
------
users, administrators, support_agents, ticket_categories, tickets, messages,
ticket_assignments, ticket_status_history, customer_feedback, knowledge_base,
notifications, system_settings, audit_logs
"""
from __future__ import annotations

import enum
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base, BigIntPK, TimestampMixin


# ─────────────────────────────────────────────────────────────── enums
class TicketStatus(str, enum.Enum):
    OPEN = "open"
    PENDING = "pending"
    ASSIGNED = "assigned"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class MessageDirection(str, enum.Enum):
    INBOUND = "inbound"      # customer -> system
    OUTBOUND = "outbound"    # system -> customer
    INTERNAL = "internal"    # internal note (never sent to customer)


class SenderType(str, enum.Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    ADMIN = "admin"
    AI = "ai"
    SYSTEM = "system"


class ContentType(str, enum.Enum):
    TEXT = "text"
    PHOTO = "photo"
    DOCUMENT = "document"
    VOICE = "voice"
    VIDEO = "video"
    STICKER = "sticker"
    OTHER = "other"


class AdminRole(str, enum.Enum):
    OWNER = "owner"
    ADMIN = "admin"
    AGENT = "agent"


class TicketSource(str, enum.Enum):
    BOT = "bot"
    DASHBOARD = "dashboard"
    SYSTEM = "system"


class NotificationType(str, enum.Enum):
    TICKET_CREATED = "ticket_created"
    AGENT_REPLY = "agent_reply"
    SLA_BREACH = "sla_breach"
    FOLLOW_UP = "follow_up"
    BROADCAST = "broadcast"
    URGENT = "urgent"
    FEEDBACK_REQUEST = "feedback_request"


class NotificationChannel(str, enum.Enum):
    TELEGRAM = "telegram"
    EMAIL = "email"
    DASHBOARD = "dashboard"


def _enum(enum_cls: type, name: str) -> Enum:
    """Portable enum column (VARCHAR + CHECK) that works on SQLite and Postgres."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        validate_strings=True,
        length=32,
        values_callable=lambda e: [m.value for m in e],
    )


# ─────────────────────────────────────────────────────────────── users
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64))
    first_name: Mapped[Optional[str]] = mapped_column(String(128))
    last_name: Mapped[Optional[str]] = mapped_column(String(128))
    language: Mapped[str] = mapped_column(String(8), default="ckb", server_default="ckb")
    phone: Mapped[Optional[str]] = mapped_column(String(32))

    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    ban_reason: Mapped[Optional[str]] = mapped_column(Text)
    is_blocked_bot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

    message_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    internal_notes: Mapped[Optional[str]] = mapped_column(Text)

    first_seen_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    tickets: Mapped[List["Ticket"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    messages: Mapped[List["Message"]] = relationship(back_populates="user")

    @property
    def display_name(self) -> str:
        parts = [self.first_name or "", self.last_name or ""]
        name = " ".join(p for p in parts if p).strip()
        return name or (f"@{self.username}" if self.username else f"user:{self.telegram_id}")


# ─────────────────────────────────────────────────────────────── administrators
class Administrator(Base, TimestampMixin):
    __tablename__ = "administrators"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(128))
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[AdminRole] = mapped_column(
        _enum(AdminRole, "admin_role"), default=AdminRole.AGENT, server_default=AdminRole.AGENT.value
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime)

    agents: Mapped[List["SupportAgent"]] = relationship(back_populates="administrator")

    def has_role(self, *roles: AdminRole) -> bool:
        return self.role in roles or self.role == AdminRole.OWNER


# ─────────────────────────────────────────────────────────────── support agents
class SupportAgent(Base, TimestampMixin):
    __tablename__ = "support_agents"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, unique=True, index=True)
    administrator_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64))
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    max_concurrent: Mapped[int] = mapped_column(Integer, default=5, server_default="5")

    administrator: Mapped[Optional["Administrator"]] = relationship(back_populates="agents")
    tickets: Mapped[List["Ticket"]] = relationship(back_populates="assigned_agent")


# ─────────────────────────────────────────────────────────────── categories
class TicketCategory(Base, TimestampMixin):
    __tablename__ = "ticket_categories"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    tickets: Mapped[List["Ticket"]] = relationship(back_populates="category")
    kb_entries: Mapped[List["KnowledgeBaseEntry"]] = relationship(back_populates="category")


# ─────────────────────────────────────────────────────────────── tickets
class Ticket(Base, TimestampMixin):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_status_priority", "status", "priority"),
        Index("ix_tickets_user_created", "user_id", "created_at"),
        Index("ix_tickets_agent", "assigned_agent_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    public_ref: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ticket_categories.id", ondelete="SET NULL")
    )

    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[TicketStatus] = mapped_column(
        _enum(TicketStatus, "ticket_status"),
        default=TicketStatus.OPEN,
        server_default=TicketStatus.OPEN.value,
        index=True,
    )
    priority: Mapped[TicketPriority] = mapped_column(
        _enum(TicketPriority, "ticket_priority"),
        default=TicketPriority.NORMAL,
        server_default=TicketPriority.NORMAL.value,
        index=True,
    )
    is_urgent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    urgency_reason: Mapped[Optional[str]] = mapped_column(Text)
    is_escalated: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

    source: Mapped[TicketSource] = mapped_column(
        _enum(TicketSource, "ticket_source"),
        default=TicketSource.BOT,
        server_default=TicketSource.BOT.value,
    )
    channel: Mapped[str] = mapped_column(String(16), default="telegram", server_default="telegram")
    language: Mapped[str] = mapped_column(String(8), default="en", server_default="en")

    assigned_agent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("support_agents.id", ondelete="SET NULL")
    )
    assigned_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    duplicate_of_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("tickets.id", ondelete="SET NULL")
    )

    ai_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float)

    last_customer_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_agent_message_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    first_response_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    sla_due_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    user: Mapped["User"] = relationship(back_populates="tickets")
    category: Mapped[Optional["TicketCategory"]] = relationship(back_populates="tickets")
    assigned_agent: Mapped[Optional["SupportAgent"]] = relationship(back_populates="tickets")
    messages: Mapped[List["Message"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan", order_by="Message.id"
    )
    assignments: Mapped[List["TicketAssignment"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )
    status_history: Mapped[List["TicketStatusHistory"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )
    feedback: Mapped[Optional["CustomerFeedback"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan", uselist=False
    )
    duplicate_of: Mapped[Optional["Ticket"]] = relationship(
        remote_side="Ticket.id", foreign_keys=[duplicate_of_id]
    )


# ─────────────────────────────────────────────────────────────── Telegram forum topics
class TicketTelegramThread(Base):
    """Maps a support ticket to its dedicated Telegram forum topic."""

    __tablename__ = "ticket_telegram_threads"
    __table_args__ = (
        UniqueConstraint("ticket_id", name="uq_ticket_telegram_threads_ticket_id"),
        UniqueConstraint("chat_id", "message_thread_id", name="uq_ticket_telegram_threads_topic"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    message_thread_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))


# ─────────────────────────────────────────────────────────────── messages
class Message(Base, TimestampMixin):
    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_ticket_created", "ticket_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )

    direction: Mapped[MessageDirection] = mapped_column(
        _enum(MessageDirection, "message_direction"), nullable=False
    )
    sender_type: Mapped[SenderType] = mapped_column(
        _enum(SenderType, "sender_type"), nullable=False
    )
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    agent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("support_agents.id", ondelete="SET NULL")
    )

    content: Mapped[str] = mapped_column(Text, default="")
    content_type: Mapped[ContentType] = mapped_column(
        _enum(ContentType, "content_type"),
        default=ContentType.TEXT,
        server_default=ContentType.TEXT.value,
    )
    file_id: Mapped[Optional[str]] = mapped_column(String(255))
    file_path: Mapped[Optional[str]] = mapped_column(String(512))
    caption: Mapped[Optional[str]] = mapped_column(Text)

    extra: Mapped[Optional[dict]] = mapped_column("meta", JSON)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float)
    ai_sources: Mapped[Optional[list]] = mapped_column(JSON)

    is_read: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    telegram_message_id: Mapped[Optional[int]] = mapped_column(BigInteger)

    ticket: Mapped["Ticket"] = relationship(back_populates="messages")
    user: Mapped[Optional["User"]] = relationship(back_populates="messages")


# ─────────────────────────────────────────────────────────────── assignments
class TicketAssignment(Base):
    __tablename__ = "ticket_assignments"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("support_agents.id", ondelete="SET NULL")
    )
    assigned_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    assigned_by_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))

    ticket: Mapped["Ticket"] = relationship(back_populates="assignments")


# ─────────────────────────────────────────────────────────────── status history
class TicketStatusHistory(Base):
    __tablename__ = "ticket_status_history"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[Optional[str]] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_by_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )
    changed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    note: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))

    ticket: Mapped["Ticket"] = relationship(back_populates="status_history")


# ─────────────────────────────────────────────────────────────── feedback
class CustomerFeedback(Base):
    __tablename__ = "customer_feedback"
    __table_args__ = (UniqueConstraint("ticket_id", name="uq_customer_feedback_ticket_id"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)   # 1..5
    comment: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))

    ticket: Mapped["Ticket"] = relationship(back_populates="feedback")


# ─────────────────────────────────────────────────────────────── knowledge base
class KnowledgeBaseEntry(Base, TimestampMixin):
    __tablename__ = "knowledge_base"
    __table_args__ = (Index("ix_kb_active_language", "is_active", "language"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    category_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ticket_categories.id", ondelete="SET NULL")
    )
    tags: Mapped[Optional[str]] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(8), default="en", server_default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    weight: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    usage_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    embedding: Mapped[Optional[list]] = mapped_column(JSON)
    created_by_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )

    category: Mapped[Optional["TicketCategory"]] = relationship(back_populates="kb_entries")


# ─────────────────────────────────────────────────────────────── notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="CASCADE")
    )
    ticket_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))

    type: Mapped[NotificationType] = mapped_column(
        _enum(NotificationType, "notification_type"), nullable=False
    )
    channel: Mapped[NotificationChannel] = mapped_column(
        _enum(NotificationChannel, "notification_channel"),
        default=NotificationChannel.TELEGRAM,
        server_default=NotificationChannel.TELEGRAM.value,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="")
    is_sent: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))


# ─────────────────────────────────────────────────────────────── system settings
class SystemSetting(Base, TimestampMixin):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, default="")
    value_type: Mapped[str] = mapped_column(String(16), default="string", server_default="string")
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    updated_by_admin_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("administrators.id", ondelete="SET NULL")
    )


# ─────────────────────────────────────────────────────────────── audit logs
class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_actor_created", "actor_type", "created_at"),)

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    actor_type: Mapped[str] = mapped_column(String(24), default="system")   # admin|agent|user|system
    actor_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[Optional[str]] = mapped_column(String(48))
    entity_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    extra: Mapped[Optional[dict]] = mapped_column("meta", JSON)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64))
    user_agent: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=text("CURRENT_TIMESTAMP"))


__all__ = [
    "User",
    "Administrator",
    "SupportAgent",
    "TicketCategory",
    "Ticket",
    "TicketTelegramThread",
    "Message",
    "TicketAssignment",
    "TicketStatusHistory",
    "CustomerFeedback",
    "KnowledgeBaseEntry",
    "Notification",
    "SystemSetting",
    "AuditLog",
    "TicketStatus",
    "TicketPriority",
    "MessageDirection",
    "SenderType",
    "ContentType",
    "AdminRole",
    "TicketSource",
    "NotificationType",
    "NotificationChannel",
]
