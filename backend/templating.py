"""Shared Jinja2 template environment for the dashboard."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import Request
from fastapi.templating import Jinja2Templates

from config.settings import settings

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _fmt_datetime(value: Optional[datetime]) -> str:
    if not value:
        return "—"
    if isinstance(value, str):
        return value
    return value.strftime("%Y-%m-%d %H:%M")


def _fmt_relative(value: Optional[datetime]) -> str:
    if not value:
        return "—"
    if isinstance(value, str):
        return value
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    delta = (now - value).total_seconds()
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{int(delta // 60)}m ago"
    if delta < 86400:
        return f"{int(delta // 3600)}h ago"
    return f"{int(delta // 86400)}d ago"


def _fmt_minutes(value: Optional[float]) -> str:
    if value is None:
        return "—"
    if value < 60:
        return f"{value:.0f}m"
    return f"{value / 60:.1f}h"


templates.env.filters["dt"] = _fmt_datetime
templates.env.filters["ago"] = _fmt_relative
templates.env.filters["minutes"] = _fmt_minutes
templates.env.globals["app_name"] = settings.app_name


def render(request: Request, template: str, context: dict):
    return templates.TemplateResponse(template, {"request": request, **context})


__all__ = ["templates", "render", "BASE_DIR"]
