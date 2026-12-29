"""
Sensor reading ingestion service.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.iot_device import IotDevice
from app.models.sensor_reading import SensorReading
from app.repositories.device_repo import DeviceRepository
from app.repositories.reading_repo import ReadingRepository
from app.schemas.reading import IngestResponse, SensorReadingIngest

_rate_windows: dict[int, deque] = defaultdict(lambda: deque())


def _check_rate_limit(device_pk: int) -> None:
    now = time.monotonic()
    window = _rate_windows[device_pk]
    cutoff = now - 60.0
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= settings.DEVICE_READING_RATE_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {settings.DEVICE_READING_RATE_LIMIT} readings/min",
        )
    window.append(now)


def _validate_ranges(payload: SensorReadingIngest) -> tuple[bool, Optional[str]]:
    flags = []

    if payload.temperature_c is not None:
        if payload.temperature_c < settings.TEMP_MIN_C or payload.temperature_c > settings.TEMP_MAX_C:
            raise HTTPException(status_code=422, detail=f"temperature_c {payload.temperature_c} outside valid range")
        if payload.temperature_c < 10 or payload.temperature_c > 50:
            flags.append(f"temperature_c={payload.temperature_c:.1f} outside typical hive range 10-50°C")

    if payload.humidity_pct is not None:
        if payload.humidity_pct < settings.HUMIDITY_MIN_PCT or payload.humidity_pct > settings.HUMIDITY_MAX_PCT:
            raise HTTPException(status_code=422, detail=f"humidity_pct {payload.humidity_pct} outside valid range")

    if payload.weight_kg is not None:
        if payload.weight_kg < settings.WEIGHT_MIN_KG or payload.weight_kg > settings.WEIGHT_MAX_KG:
            raise HTTPException(status_code=422, detail=f"weight_kg {payload.weight_kg} outside valid range")

    if payload.sound_level is not None:
        if payload.sound_level < settings.SOUND_MIN or payload.sound_level > settings.SOUND_MAX:
            raise HTTPException(status_code=422, detail=f"sound_level {payload.sound_level} outside valid range")

    if payload.wifi_rssi is not None:
        if payload.wifi_rssi < settings.RSSI_MIN or payload.wifi_rssi > settings.RSSI_MAX:
            flags.append(f"wifi_rssi={payload.wifi_rssi} outside expected range")

    now_utc = datetime.now(timezone.utc)
    drift_s = abs((payload.ts - now_utc).total_seconds())
    if drift_s > 300:
        flags.append(f"ts drift {drift_s:.0f}s > 300s")

    if flags:
        return True, "; ".join(flags)
    return False, None


async def ingest_reading(
    payload: SensorReadingIngest,
    raw_api_key: str,
    db: AsyncSession,
    ws_bus=None,
) -> IngestResponse:
    device_repo = DeviceRepository(db)
    reading_repo = ReadingRepository(db)

    # 1. Device lookup
    device = await device_repo.get_by_device_id_str(payload.device_id)
    if not device:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown device")
    if not device.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Device is inactive")

    # 2. API key verification
    if not await device_repo.verify_api_key(device, raw_api_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid device key")

    # 3. Device must be associated with a hive
    if not device.hive_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Device is not associated with a hive",
        )

    # 4. Rate limit
    _check_rate_limit(device.id)

    # 5. Deduplication
    if await reading_repo.exists_duplicate(device.id, payload.seq):
        return IngestResponse(status="duplicate", reading_id=-1)

    # 6. Range validation
    is_flagged, flag_reason = _validate_ranges(payload)

    # 7. Create reading
    reading = SensorReading(
        hive_id=device.hive_id,
        device_id=device.id,
        device_device_id=payload.device_id,
        seq=payload.seq,
        ts=payload.ts,
        temperature_c=payload.temperature_c,
        humidity_pct=payload.humidity_pct,
        weight_kg=payload.weight_kg,
        sound_level=payload.sound_level,
        wifi_rssi=payload.wifi_rssi,
        fw_version=payload.fw_version,
        is_flagged=is_flagged,
        flag_reason=flag_reason,
    )
    reading = await reading_repo.create(reading)

    # 8. Update device metadata
    device.last_seen_at = datetime.now(timezone.utc)
    device.last_seq = payload.seq
    device.total_readings = (device.total_readings or 0) + 1
    if payload.fw_version:
        device.fw_version = payload.fw_version
    db.add(device)

    # 9. WebSocket push
    if ws_bus is not None:
        await ws_bus.publish(device.hive_id, {
            "type": "reading",
            "hive_id": device.hive_id,
            "reading": {
                "id": reading.id,
                "hive_id": reading.hive_id,
                "device_id": reading.device_id,
                "seq": reading.seq,
                "ts": reading.ts.isoformat(),
                "temperature_c": reading.temperature_c,
                "humidity_pct": reading.humidity_pct,
                "weight_kg": reading.weight_kg,
                "sound_level": reading.sound_level,
                "wifi_rssi": reading.wifi_rssi,
                "fw_version": reading.fw_version,
                "is_flagged": bool(reading.is_flagged),
            }
        })

    return IngestResponse(reading_id=reading.id, flagged=is_flagged, flag_reason=flag_reason)
