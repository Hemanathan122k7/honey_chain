"""
Device management endpoints — register, list, detail, update, delete, rotate key,
and Direct ESP32 IP Bridge / Poll.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, List, Optional
import httpx

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, verify_hive_ownership
from app.db.session import get_db
from app.models.hive import Hive
from app.models.iot_device import IotDevice
from app.models.sensor_reading import SensorReading
from app.repositories.device_repo import DeviceRepository
from app.repositories.hive_repo import HiveRepository
from app.repositories.reading_repo import ReadingRepository
from app.schemas.device import DeviceApiKeyResponse, DevicePublic, DeviceRegister, DeviceUpdate
from app.websockets.manager import ws_manager

router = APIRouter(prefix="/devices", tags=["devices"])


class PollEsp32Request(BaseModel):
    esp32_ip: str
    hive_id: int


class PollEsp32Response(BaseModel):
    status: str
    ip: str
    reading: Optional[dict] = None
    detail: Optional[str] = None


@router.get("", response_model=List[DevicePublic])
async def list_devices(current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    repo = DeviceRepository(db)
    return await repo.list_for_user(current_user)


@router.post("/poll-esp32", response_model=PollEsp32Response)
async def poll_esp32_direct(
    data: PollEsp32Request,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """
    Connects to the ESP32 directly via its LAN IP address,
    fetches the live sensor readings from http://<esp32_ip>/readings,
    ingests them into the database, updates device state to ONLINE,
    and broadcasts to WebSocket dashboard subscribers.
    """
    await verify_hive_ownership(data.hive_id, current_user, db)

    # Clean IP format
    raw_ip = data.esp32_ip.strip()
    if raw_ip.startswith("http://"):
        raw_ip = raw_ip[7:]
    elif raw_ip.startswith("https://"):
        raw_ip = raw_ip[8:]
    raw_ip = raw_ip.rstrip("/")

    url = f"http://{raw_ip}/readings"

    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                # Try fallback path /data
                resp = await client.get(f"http://{raw_ip}/data")

            if resp.status_code != 200:
                return PollEsp32Response(
                    status="error",
                    ip=raw_ip,
                    detail=f"ESP32 returned HTTP status {resp.status_code}",
                )

            data_json = resp.json()
    except httpx.ConnectError:
        return PollEsp32Response(
            status="unreachable",
            ip=raw_ip,
            detail=f"Connection refused at {raw_ip}. Ensure ESP32 is powered on and connected to the same Wi-Fi.",
        )
    except httpx.TimeoutException:
        return PollEsp32Response(
            status="timeout",
            ip=raw_ip,
            detail=f"Connection timed out at {raw_ip}. Check network or IP address.",
        )
    except Exception as exc:
        return PollEsp32Response(
            status="error",
            ip=raw_ip,
            detail=str(exc),
        )

    # Find or auto-register the device for this hive
    device_id_str = data_json.get("device_id", f"esp32-ip-{raw_ip.replace('.', '-')}")
    dev_res = await db.execute(
        select(IotDevice).where(IotDevice.device_id == device_id_str)
    )
    device = dev_res.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if not device:
        # Create device entry
        device = IotDevice(
            device_id=device_id_str,
            hive_id=data.hive_id,
            owner_id=current_user.id,
            api_key_hash="direct_ip_connected",
            fw_version=data_json.get("fw_version", "1.3.0-lm393"),
            last_seen_at=now,
            notes=f"Direct IP connect: {raw_ip}",
        )
        db.add(device)
        await db.flush()
        await db.refresh(device)
    else:
        device.hive_id = data.hive_id
        device.last_seen_at = now
        device.fw_version = data_json.get("fw_version", device.fw_version)
        device.total_readings = (device.total_readings or 0) + 1
        db.add(device)

    # Parse sensor values
    temp_c = data_json.get("temperature_c")
    if temp_c is not None:
        try:
            temp_c = float(temp_c)
        except (ValueError, TypeError):
            temp_c = None

    hum_pct = data_json.get("humidity_pct")
    if hum_pct is not None:
        try:
            hum_pct = float(hum_pct)
        except (ValueError, TypeError):
            hum_pct = None

    weight_kg = data_json.get("weight_kg")
    if weight_kg is not None:
        try:
            weight_kg = float(weight_kg)
        except (ValueError, TypeError):
            weight_kg = None

    sound_lvl = data_json.get("sound_level")
    if sound_lvl is not None:
        try:
            sound_lvl = float(sound_lvl)
        except (ValueError, TypeError):
            sound_lvl = None

    rssi = data_json.get("wifi_rssi")
    if rssi is not None:
        try:
            rssi = float(rssi)
        except (ValueError, TypeError):
            rssi = None

    seq_num = data_json.get("seq", 0)

    # Create reading in database
    reading = SensorReading(
        hive_id=data.hive_id,
        device_id=device.id,
        device_device_id=device.device_id,
        seq=seq_num,
        ts=now,
        temperature_c=temp_c,
        humidity_pct=hum_pct,
        weight_kg=weight_kg,
        sound_level=sound_lvl,
        wifi_rssi=rssi,
        fw_version=data_json.get("fw_version", "1.3.0-lm393"),
    )
    db.add(reading)
    await db.commit()

    # Broadcast over WebSocket bus to all dashboard listeners
    reading_dict = {
        "id": reading.id,
        "hive_id": data.hive_id,
        "device_id": device.id,
        "seq": seq_num,
        "ts": now.isoformat(),
        "temperature_c": temp_c,
        "humidity_pct": hum_pct,
        "weight_kg": weight_kg,
        "sound_level": sound_lvl,
        "wifi_rssi": rssi,
        "fw_version": reading.fw_version,
    }
    await ws_manager.publish(data.hive_id, {
        "type": "reading",
        "hive_id": data.hive_id,
        "reading": reading_dict,
    })

    return PollEsp32Response(
        status="connected",
        ip=raw_ip,
        reading=reading_dict,
    )


@router.post("", response_model=DeviceApiKeyResponse, status_code=status.HTTP_201_CREATED)
async def register_device(
    data: DeviceRegister,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    device_repo = DeviceRepository(db)
    hive_repo = HiveRepository(db)

    existing = await device_repo.get_by_device_id_str(data.device_id)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="device_id already registered")

    if data.hive_id:
        hive = await hive_repo.get_by_id_for_user(data.hive_id, current_user)
        if not hive:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hive not found")

    device, raw_key = await device_repo.create(data, owner_id=current_user.id)
    return DeviceApiKeyResponse(device_id=device.device_id, raw_api_key=raw_key)


@router.get("/{device_pk}", response_model=DevicePublic)
async def get_device(device_pk: int, current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    repo = DeviceRepository(db)
    device = await repo.get_by_id_for_user(device_pk, current_user)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    return device


@router.patch("/{device_pk}", response_model=DevicePublic)
async def update_device(
    device_pk: int,
    data: DeviceUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    device_repo = DeviceRepository(db)
    hive_repo = HiveRepository(db)

    device = await device_repo.get_by_id_for_user(device_pk, current_user)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")

    if data.hive_id:
        hive = await hive_repo.get_by_id_for_user(data.hive_id, current_user)
        if not hive:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hive not found")

    return await device_repo.update(device, data)


@router.post("/{device_pk}/rotate-key", response_model=DeviceApiKeyResponse)
async def rotate_api_key(
    device_pk: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = DeviceRepository(db)
    device = await repo.get_by_id_for_user(device_pk, current_user)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    raw_key = await repo.rotate_key(device)
    return DeviceApiKeyResponse(device_id=device.device_id, raw_api_key=raw_key)


@router.delete("/{device_pk}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_device(
    device_pk: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = DeviceRepository(db)
    device = await repo.get_by_id_for_user(device_pk, current_user)
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    await repo.delete(device)
