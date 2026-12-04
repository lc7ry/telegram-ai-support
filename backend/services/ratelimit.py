"""Anti-spam: rate limiting, flood control and repeat/abuse detection.

Buckets are kept in memory (the bot runs in a single process). Everything is
guarded by an ``asyncio.Lock`` so concurrent handler tasks cannot race.

For a multi-process deployment, swap the backing store for Redis — only the two
classes below would change; :func:`check_incoming` stays the same.
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Hashable

from ai.knowledge_base import normalize
from config.settings import settings


@dataclass
class RateLimitResult:
    allowed: bool
    reason: str = ""
    retry_after: int = 0

    def __bool__(self) -> bool:  # allow ``if not result:``
        return self.allowed


class SlidingWindowLimiter:
    """Allow at most ``max_events`` per ``window_seconds`` for a given key."""

    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max(1, int(max_events))
        self.window = max(1, int(window_seconds))
        self._events: Dict[Hashable, Deque[float]] = {}
        self._lock = asyncio.Lock()

    async def check(self, key: Hashable) -> bool:
        """Record an attempt; return ``False`` if the limit is exceeded."""
        now = time.monotonic()
        async with self._lock:
            bucket = self._events.setdefault(key, deque())
            cutoff = now - self.window
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_events:
                return False
            bucket.append(now)
            return True

    async def retry_after(self, key: Hashable) -> int:
        """Seconds until the oldest event leaves the window."""
        now = time.monotonic()
        async with self._lock:
            bucket = self._events.get(key)
            if not bucket:
                return 0
            return max(0, int(self.window - (now - bucket[0])) + 1)

    async def reset(self, key: Hashable) -> None:
        async with self._lock:
            self._events.pop(key, None)

    async def reset_all(self) -> None:
        async with self._lock:
            self._events.clear()


class RepeatTracker:
    """Detect a burst of identical messages (copy-paste flooding)."""

    def __init__(self, *, window_seconds: int = 120, max_repeats: int = 4) -> None:
        self.window = max(1, int(window_seconds))
        self.max_repeats = max(1, int(max_repeats))
        self._seen: Dict[Hashable, Deque[tuple]] = {}
        self._lock = asyncio.Lock()

    async def is_abusive(self, key: Hashable, text: str) -> bool:
        normalized = normalize(text or "")
        if not normalized:
            return False
        now = time.monotonic()
        async with self._lock:
            bucket = self._seen.setdefault(key, deque())
            cutoff = now - self.window
            while bucket and bucket[0][0] < cutoff:
                bucket.popleft()
            repeats = sum(1 for _, value in bucket if value == normalized)
            bucket.append((now, normalized))
            return repeats >= self.max_repeats

    async def reset(self, key: Hashable) -> None:
        async with self._lock:
            self._seen.pop(key, None)


# ── process-wide instances (configured from .env) ──────────────────────────
rate_limiter = SlidingWindowLimiter(settings.rate_limit_max_messages, settings.rate_limit_window)
flood_limiter = SlidingWindowLimiter(settings.flood_limit_messages, settings.flood_limit_window)
repeat_tracker = RepeatTracker()


async def check_incoming(telegram_id: int, text: str = "") -> RateLimitResult:
    """Gate one incoming customer message.

    Order: tight rate limit → broad flood limit → repeated-message abuse.
    """
    if not await rate_limiter.check(telegram_id):
        return RateLimitResult(
            False, "rate_limited", await rate_limiter.retry_after(telegram_id)
        )
    if not await flood_limiter.check(telegram_id):
        return RateLimitResult(
            False, "flood", await flood_limiter.retry_after(telegram_id)
        )
    if text and await repeat_tracker.is_abusive(telegram_id, text):
        return RateLimitResult(False, "abuse_repeat", 60)
    return RateLimitResult(True)


async def reset_user(telegram_id: int) -> None:
    await rate_limiter.reset(telegram_id)
    await flood_limiter.reset(telegram_id)
    await repeat_tracker.reset(telegram_id)


async def reset_all() -> None:
    await rate_limiter.reset_all()
    await flood_limiter.reset_all()
    await repeat_tracker.reset()
