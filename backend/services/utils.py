"""Small shared helpers for the service layer."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

# Reference codes avoid ambiguous characters (0/O, 1/I).
_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def utcnow() -> datetime:
    """Naive UTC timestamp, matching the ``DateTime`` columns in the schema."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_ref(prefix: str = "TKT", length: int = 6) -> str:
    """Human-friendly, unique-enough public reference (e.g. ``TKT-7F2KQP``)."""
    body = "".join(secrets.choice(_REF_ALPHABET) for _ in range(length))
    return f"{prefix}-{body}"


def as_naive_utc(value: datetime) -> datetime:
    """Normalise a datetime to naive UTC (accepts aware or naive input)."""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def minutes_since(value: datetime | None) -> float | None:
    """Minutes elapsed since ``value`` (naive UTC), or ``None`` if unset."""
    if value is None:
        return None
    return (utcnow() - value).total_seconds() / 60.0


def plus_minutes(minutes: int) -> datetime:
    return utcnow() + timedelta(minutes=minutes)
