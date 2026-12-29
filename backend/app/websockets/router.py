"""
WebSocket endpoint: /ws/hives/{hive_id}
JWT auth required; server pushes reading events, status changes, notifications.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import DeviceStatus, UserRole
from app.core.security import decode_token
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.repositories.hive_repo import HiveRepository
from app.repositories.user_repo import UserRepository
from app.websockets.manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websockets"])


async def _authenticate_ws(token: str, hive_id: int) -> bool:
    """
    Validate JWT and check that the user owns (or is admin of) the requested hive.
    Returns True if authorized.
    """
    try:
        payload = decode_token(token)
    except JWTError:
        return False

    if payload.get("type") != "access":
        return False

    user_id = int(payload["sub"])
    role = payload.get("role")

    async with AsyncSessionLocal() as db:
        user_repo = UserRepository(db)
        user = await user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            return False

        if role == UserRole.ADMIN.value:
            return True

        hive_repo = HiveRepository(db)
        hive = await hive_repo.get_by_id_for_user(hive_id, user)
        return hive is not None


@router.websocket("/ws/hives/{hive_id}")
async def hive_websocket(
    websocket: WebSocket,
    hive_id: int,
    token: str = Query(..., description="JWT access token"),
):
    """
    WebSocket endpoint — connect with ?token=<access_token>
    Receives: JSON push events (new_reading, status_change, notification)
    Sends (from client): ping → server echoes pong (keepalive)
    """
    authorized = await _authenticate_ws(token, hive_id)
    if not authorized:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(hive_id, websocket)
    try:
        # Send initial connected message
        await websocket.send_json({
            "type": "connected",
            "hive_id": hive_id,
            "server_time": datetime.now(timezone.utc).isoformat(),
        })

        # Keep connection alive; handle client messages
        while True:
            try:
                raw = await websocket.receive_text()
                msg = json.loads(raw)
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except (json.JSONDecodeError, KeyError):
                pass  # ignore malformed client messages

    except WebSocketDisconnect:
        logger.info(f"WS client disconnected hive_id={hive_id}")
    finally:
        await ws_manager.disconnect(hive_id, websocket)
