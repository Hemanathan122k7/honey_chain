"""
WebSocket event bus — in-process pub/sub.
Designed so the subscriber list (hive_id -> set of WebSockets) can later be
replaced with Redis pub/sub without changing the ingestion code path.
"""
from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages active WebSocket connections grouped by hive_id.
    Thread-safe for asyncio (single event loop).
    """

    def __init__(self):
        # hive_id (int) -> set of active WebSocket connections
        self._connections: Dict[int, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, hive_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[hive_id].add(websocket)
        logger.info(f"WS connected hive_id={hive_id}  total={self._count()}")

    async def disconnect(self, hive_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections[hive_id].discard(websocket)
            if not self._connections[hive_id]:
                del self._connections[hive_id]
        logger.info(f"WS disconnected hive_id={hive_id}  total={self._count()}")

    def _count(self) -> int:
        return sum(len(v) for v in self._connections.values())

    async def publish(self, hive_id: int, payload: Any) -> None:
        """Broadcast a JSON-serializable payload to all subscribers for a hive."""
        if isinstance(payload, str):
            message = payload
        else:
            message = json.dumps(payload, default=_json_default)

        dead: list[WebSocket] = []
        async with self._lock:
            listeners = set(self._connections.get(hive_id, set()))

        for ws in listeners:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)

        # Clean up dead connections
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections[hive_id].discard(ws)

    async def broadcast_all(self, payload: Any) -> None:
        """Broadcast to ALL connected clients (e.g. fleet-wide alerts)."""
        message = json.dumps(payload, default=_json_default)
        for hive_id in list(self._connections.keys()):
            await self.publish(hive_id, message)


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


# Global singleton — injected into app.state at startup
ws_manager = ConnectionManager()
