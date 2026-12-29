"""
Pydantic v2 schemas for IoT devices.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DeviceRegister(BaseModel):
    device_id: str = Field(..., min_length=4, max_length=64)
    hive_id: Optional[int] = None
    notes: Optional[str] = None


class DeviceUpdate(BaseModel):
    hive_id: Optional[int] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None
    calibration_factor: Optional[float] = None
    tare_offset_raw: Optional[float] = None


class DevicePublic(BaseModel):
    id: int
    hive_id: Optional[int]
    owner_id: int
    device_id: str
    fw_version: Optional[str]
    is_active: bool
    calibration_factor: Optional[float]
    tare_offset_raw: Optional[float]
    last_seen_at: Optional[datetime]
    last_seq: Optional[int]
    total_readings: int
    failed_readings: int
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeviceApiKeyResponse(BaseModel):
    """Returned once on registration / rotation. Store it securely — not retrievable again."""
    device_id: str
    raw_api_key: str
    message: str = "Store this key securely. It will not be shown again."
