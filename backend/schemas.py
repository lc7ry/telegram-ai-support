"""Pydantic request/response models for the REST API."""
from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ───────────────────────────────────────────────────────────── auth
class LoginForm(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)
    csrf_token: Optional[str] = None


# ───────────────────────────────────────────────────────────── tickets
class ReplyIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    internal: bool = False


class StatusIn(BaseModel):
    status: str
    note: Optional[str] = Field(default=None, max_length=500)


class AssignIn(BaseModel):
    agent_id: Optional[int] = None
    admin_id: Optional[int] = None
    note: Optional[str] = Field(default=None, max_length=500)


class EscalateIn(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)
    to_critical: bool = True


class TicketCreateIn(BaseModel):
    subject: str = Field(min_length=2, max_length=255)
    message: str = Field(default="", max_length=8000)
    priority: str = "normal"
    category_slug: Optional[str] = None
    user_id: Optional[int] = None


class SummaryIn(BaseModel):
    summary: Optional[str] = Field(default=None, max_length=2000)


# ───────────────────────────────────────────────────────────── customers
class CustomerActionIn(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class NotesIn(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=4000)


# ───────────────────────────────────────────────────────────── knowledge base
class KnowledgeBaseIn(BaseModel):
    question: str = Field(min_length=3)
    answer: str = Field(min_length=1)
    category_id: Optional[int] = None
    tags: Optional[str] = Field(default=None, max_length=255)
    language: str = "en"
    weight: int = 0
    is_active: bool = True


class KnowledgeBasePatch(BaseModel):
    question: Optional[str] = None
    answer: Optional[str] = None
    category_id: Optional[int] = None
    tags: Optional[str] = None
    language: Optional[str] = None
    weight: Optional[int] = None
    is_active: Optional[bool] = None


# ───────────────────────────────────────────────────────────── settings
class SettingsBulkIn(BaseModel):
    values: Dict[str, str]


# ───────────────────────────────────────────────────────────── admins / agents
class AdministratorIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=200)
    email: Optional[str] = Field(default=None, max_length=255)
    full_name: Optional[str] = Field(default=None, max_length=128)
    role: str = "agent"
    is_active: bool = True


class AdministratorPatch(BaseModel):
    password: Optional[str] = Field(default=None, min_length=6, max_length=200)
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class AgentIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    telegram_id: Optional[int] = None
    username: Optional[str] = Field(default=None, max_length=64)
    max_concurrent: int = 5
    is_active: bool = True
    is_available: bool = True


class AgentPatch(BaseModel):
    name: Optional[str] = None
    telegram_id: Optional[int] = None
    username: Optional[str] = None
    max_concurrent: Optional[int] = None
    is_active: Optional[bool] = None
    is_available: Optional[bool] = None


# ───────────────────────────────────────────────────────────── broadcast
class BroadcastIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


__all__ = [
    "LoginForm",
    "ReplyIn",
    "StatusIn",
    "AssignIn",
    "EscalateIn",
    "TicketCreateIn",
    "SummaryIn",
    "CustomerActionIn",
    "NotesIn",
    "KnowledgeBaseIn",
    "KnowledgeBasePatch",
    "SettingsBulkIn",
    "AdministratorIn",
    "AdministratorPatch",
    "AgentIn",
    "AgentPatch",
    "BroadcastIn",
    "List",
]
