"""
Sensor data ingestion endpoint.
ESP32 POSTs here with X-Device-Key header.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.reading import IngestResponse, SensorReadingIngest
from app.services.ingestion_service import ingest_reading

router = APIRouter(prefix="/readings", tags=["ingestion"])


@router.post("", response_model=IngestResponse)
async def ingest(
    payload: SensorReadingIngest,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_device_key: Annotated[str, Header()] = "",
    request: Request = None,
):
    """
    Accepts sensor readings from ESP32 devices.
    Requires X-Device-Key header with the per-device API key.
    """
    # Grab ws_bus from app state if available (set in Phase 3)
    ws_bus = getattr(request.app.state, "ws_bus", None) if request else None
    return await ingest_reading(payload, raw_api_key=x_device_key, db=db, ws_bus=ws_bus)
