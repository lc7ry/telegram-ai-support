"""HTTP layer: auth protection, login flow and a protected JSON endpoint."""
from __future__ import annotations

import re

from starlette.testclient import TestClient

from backend.main import app
from config.settings import settings

_CSRF_RE = re.compile(r'name="csrf_token"\s+value="([^"]+)"')


def _client() -> TestClient:
    return TestClient(app, follow_redirects=False)


def test_dashboard_requires_login():
    client = _client()
    response = client.get("/dashboard")
    assert response.status_code in (303, 307)


def test_api_requires_auth():
    client = _client()
    assert client.get("/api/overview").status_code == 401
    assert client.get("/api/me").status_code == 401


def test_login_rejects_bad_credentials():
    client = _client()
    page = client.get("/login")
    token = _CSRF_RE.search(page.text).group(1)
    response = client.post(
        "/login",
        data={
            "username": settings.bootstrap_admin_username,
            "password": "wrong-password",
            "csrf_token": token,
            "next": "/dashboard",
        },
    )
    assert response.status_code == 200
    assert "Invalid username or password" in response.text


def test_login_then_access_all_pages():
    client = _client()
    page = client.get("/login")
    token = _CSRF_RE.search(page.text).group(1)

    login = client.post(
        "/login",
        data={
            "username": settings.bootstrap_admin_username,
            "password": settings.bootstrap_admin_password,
            "csrf_token": token,
            "next": "/dashboard",
        },
    )
    assert login.status_code == 303

    for path in (
        "/dashboard",
        "/dashboard/tickets",
        "/dashboard/customers",
        "/dashboard/analytics",
        "/dashboard/knowledge-base",
        "/dashboard/settings",
        "/dashboard/agents",
        "/dashboard/audit",
    ):
        response = client.get(path)
        assert response.status_code == 200, (path, response.status_code)

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["username"] == settings.bootstrap_admin_username
