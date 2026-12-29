"""
Pydantic v2 schemas for sensor readings (ingestion contract and response).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class SensorReadingIngest(BaseModel):
    """
    JSON payload sent by the ESP32 every 5 seconds.
    All sensor fields are Optional — None means sensor failed/absent.
    Missing/failed sensors MUST be sent as null, never as 0.
    """
    device_id: str = Field(..., min_length=4, max_length=64)
    seq: int = Field(..., ge=0)
    ts: datetime  # ISO 8601 UTC from NTP
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    weight_kg: Optional[float] = None
    sound_level: Optional[float] = None
    wifi_rssi: Optional[float] = None
    fw_version: Optional[str] = Field(None, max_length=32)

    @model_validator(mode="after")
    def ts_must_be_utc_aware(self) -> "SensorReadingIngest":
        if self.ts.tzinfo is None:
            raise ValueError("ts must be timezone-aware (UTC)")
        return self


class SensorReadingPublic(BaseModel):
    id: int
    hive_id: int
    device_id: int
    seq: int
    ts: datetime
    received_at: datetime
    temperature_c: Optional[float]
    humidity_pct: Optional[float]
    weight_kg: Optional[float]
    sound_level: Optional[float]
    wifi_rssi: Optional[float]
    fw_version: Optional[str]
    is_flagged: bool
    flag_reason: Optional[str]

    model_config = {"from_attributes": True}


class IngestResponse(BaseModel):
    status: str = "accepted"
    reading_id: int
    flagged: bool = False
    flag_reason: Optional[str] = None
