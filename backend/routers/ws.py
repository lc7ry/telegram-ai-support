"""WebSocket endpoint for live dashboard updates."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from backend.deps import read_session
from backend.websocket import manager

router = APIRouter()


@router.websocket("/ws")
async def dashboard_socket(websocket: WebSocket) -> None:
    # Reuse the signed session cookie for authentication.
    session_data = read_session(websocket)  # type: ignore[arg-type]
    if not session_data:
        await websocket.close(code=4401)
        return

    await manager.connect(websocket)
    try:
        await websocket.send_json({"type": "connected", "payload": {"clients": manager.count}})
        while True:
            # Keep the connection alive; the client may send pings.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001 - never crash the server on a socket error
        pass
    finally:
        await manager.disconnect(websocket)


__all__ = ["router"]
