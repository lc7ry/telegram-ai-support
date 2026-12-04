"""Security primitives: password hashing, signed sessions and CSRF tokens.

Nothing here reads or writes a hard-coded secret — everything derives from
``settings.secret_key``.
"""
from __future__ import annotations

import hmac
import secrets
from datetime import datetime, timezone
from typing import Any, Optional

import bcrypt
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config.settings import settings

_BCRYPT_ROUNDS = 12
_BCRYPT_MAX_BYTES = 72          # bcrypt silently truncates beyond 72 bytes
_SESSION_SALT = "support-session"


# ─────────────────────────────────────────────────────────── passwords
def _prepare(plain: str) -> bytes:
    return plain.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(plain: str) -> str:
    if not plain:
        raise ValueError("password must not be empty")
    hashed = bcrypt.hashpw(_prepare(plain), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS))
    return hashed.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(_prepare(plain), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def needs_rehash(hashed: str) -> bool:
    try:
        cost = int(hashed.split("$")[2])
    except (IndexError, ValueError):
        return True
    return cost < _BCRYPT_ROUNDS


# ─────────────────────────────────────────────────────────── sessions
def _serializer(salt: str = _SESSION_SALT) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.secret_key, salt=salt)


def sign_session(data: dict[str, Any]) -> str:
    return _serializer().dumps(data)


def load_session(token: Optional[str], max_age: Optional[int] = None) -> Optional[dict]:
    if not token:
        return None
    try:
        return _serializer().loads(token, max_age=max_age or settings.session_max_age)
    except (BadSignature, SignatureExpired):
        return None
    except Exception:
        return None


# ─────────────────────────────────────────────────────────── CSRF
def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf(submitted: Optional[str], expected: Optional[str]) -> bool:
    if not submitted or not expected:
        return False
    return hmac.compare_digest(submitted, expected)


# ─────────────────────────────────────────────────────────── misc
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def secure_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)
