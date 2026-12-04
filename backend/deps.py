"""FastAPI dependencies: database session, dashboard authentication and RBAC.

Authentication uses a signed session cookie (itsdangerous). Mutating requests
must also carry a CSRF token that matches the one stored in the session.
"""
from __future__ import annotations

from typing import AsyncIterator, Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services import agents as agents_service
from backend.services.rbac import Permission, has_permission
from backend.services.security import load_session, verify_csrf
from config.settings import settings
from database.models import Administrator
from database.session import session_scope

SESSION_ADMIN_KEY = "aid"
SESSION_CSRF_KEY = "csrf"


# ───────────────────────────────────────────────────────────── database
async def get_db() -> AsyncIterator[AsyncSession]:
    """Per-request session; commits on success, rolls back on error."""
    async with session_scope() as session:
        yield session


# ───────────────────────────────────────────────────────────── session helpers
def read_session(request: Request) -> Optional[dict]:
    token = request.cookies.get(settings.session_cookie)
    return load_session(token)


def session_csrf(request: Request) -> Optional[str]:
    data = read_session(request)
    return data.get(SESSION_CSRF_KEY) if data else None


# ───────────────────────────────────────────────────────────── current admin
async def current_admin(
    request: Request, session: AsyncSession = Depends(get_db)
) -> Optional[Administrator]:
    data = read_session(request)
    if not data:
        return None
    admin_id = data.get(SESSION_ADMIN_KEY)
    if not admin_id:
        return None
    admin = await agents_service.get_administrator(session, int(admin_id))
    if admin is None or not admin.is_active:
        return None
    return admin


async def require_admin_page(
    admin: Optional[Administrator] = Depends(current_admin),
) -> Administrator:
    """For HTML routes: bounce unauthenticated visitors to the login page."""
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/login"}
        )
    return admin


async def require_admin_api(
    admin: Optional[Administrator] = Depends(current_admin),
) -> Administrator:
    """For JSON routes: return 401 instead of redirecting."""
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return admin


def require_permission(permission: Permission) -> Callable[..., Administrator]:
    """Dependency factory enforcing a single permission."""

    async def _dependency(
        admin: Administrator = Depends(require_admin_api),
    ) -> Administrator:
        if not has_permission(admin.role, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return admin

    return _dependency


# ───────────────────────────────────────────────────────────── CSRF
async def enforce_csrf(request: Request) -> None:
    """Dependency for mutating JSON endpoints."""
    expected = session_csrf(request)
    submitted = request.headers.get("x-csrf-token") or request.headers.get("X-CSRF-Token")
    if not verify_csrf(submitted, expected):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")


__all__ = [
    "get_db",
    "read_session",
    "session_csrf",
    "current_admin",
    "require_admin_page",
    "require_admin_api",
    "require_permission",
    "enforce_csrf",
    "SESSION_ADMIN_KEY",
    "SESSION_CSRF_KEY",
]
