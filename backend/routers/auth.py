"""Authentication routes: login form, login submit and logout."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from backend.deps import SESSION_ADMIN_KEY, SESSION_CSRF_KEY, get_db, read_session
from backend.services import agents as agents_service
from backend.services.audit import log_action
from backend.services.security import load_session, new_csrf_token, sign_session, verify_csrf
from backend.templating import render
from config.settings import settings

router = APIRouter()

LOGIN_CSRF_COOKIE = "ss_login_csrf"
LOGIN_CSRF_MAX_AGE = 1800


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def _issue_login_csrf(response: Response, token: str) -> None:
    response.set_cookie(
        LOGIN_CSRF_COOKIE,
        sign_session({"csrf": token}),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=LOGIN_CSRF_MAX_AGE,
    )


def _read_login_csrf(request: Request) -> str:
    data = load_session(request.cookies.get(LOGIN_CSRF_COOKIE), max_age=LOGIN_CSRF_MAX_AGE)
    return (data or {}).get("csrf", "")


def _login_page(request: Request, *, error: str | None = None, next_url: str = "/dashboard") -> HTMLResponse:
    token = new_csrf_token()
    response = render(
        request,
        "login.html",
        {"error": error, "csrf_token": token, "next": next_url, "app_name": settings.app_name},
    )
    _issue_login_csrf(response, token)
    return response


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, next: str = "/dashboard") -> Response:
    if read_session(request):
        return RedirectResponse(url=next or "/dashboard", status_code=303)
    return _login_page(request, next_url=next or "/dashboard")


@router.post("/login")
async def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(""),
    next: str = Form("/dashboard"),
    session: AsyncSession = Depends(get_db),
) -> Response:
    if not verify_csrf(csrf_token, _read_login_csrf(request)):
        return _login_page(request, error="Your session expired. Please try again.", next_url=next)

    admin = await agents_service.authenticate(session, username, password)
    if admin is None:
        await log_action(
            session,
            action="login.failed",
            actor_type="admin",
            extra={"username": username},
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
        return _login_page(request, error="Invalid username or password.", next_url=next)

    await log_action(
        session,
        action="login.success",
        actor_type="admin",
        actor_id=admin.id,
        entity_type="administrator",
        entity_id=admin.id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )

    session_token = sign_session(
        {SESSION_ADMIN_KEY: admin.id, SESSION_CSRF_KEY: new_csrf_token()}
    )
    response = RedirectResponse(url=next or "/dashboard", status_code=303)
    response.set_cookie(
        settings.session_cookie,
        session_token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_max_age,
    )
    response.delete_cookie(LOGIN_CSRF_COOKIE)
    return response


@router.get("/logout")
@router.post("/logout")
async def logout() -> Response:
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(settings.session_cookie)
    return response


__all__ = ["router"]
