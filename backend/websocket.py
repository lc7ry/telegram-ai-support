"""Realtime fan-out for the dashboard.

A single in-process connection manager. When the bot (or the API) changes a
ticket it calls :func:`broadcast_event`; every connected dashboard receives the
JSON payload and refreshes the affected widgets.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Set

from starlette.websockets import WebSocket, WebSocketState

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    @property
    def count(self) -> int:
        return len(self._connections)

    async def broadcast(self, event: Dict[str, Any]) -> None:
        async with self._lock:
            targets: List[WebSocket] = list(self._connections)
        dead: List[WebSocket] = []
        for connection in targets:
            try:
                if connection.application_state == WebSocketState.CONNECTED:
                    await connection.send_json(event)
            except Exception as exc:  # noqa: BLE001 - a dead socket must not break others
                logger.debug("dropping websocket: %s", exc)
                dead.append(connection)
        if dead:
            async with self._lock:
                for connection in dead:
                    self._connections.discard(connection)


manager = ConnectionManager()


async def broadcast_event(event_type: str, payload: Dict[str, Any] | None = None) -> None:
    """Fire-and-forget helper used across the app."""
    try:
        await manager.broadcast({"type": event_type, "payload": payload or {}})
    except Exception as exc:  # noqa: BLE001 - realtime updates are best-effort
        logger.debug("broadcast failed: %s", exc)


__all__ = ["ConnectionManager", "manager", "broadcast_event"]
