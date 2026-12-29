"""
Pydantic v2 schemas for hives.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class HiveCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    location: Optional[str] = Field(None, max_length=512)
    description: Optional[str] = None
    tare_weight_kg: float = Field(0.0, ge=0, le=200)
    bee_brood_baseline_kg: float = Field(1.5, ge=0, le=20)
    target_honey_yield_kg: float = Field(10.0, ge=0.1, le=200)
    temp_min_alert_c: Optional[float] = None
    temp_max_alert_c: Optional[float] = None
    humidity_min_alert_pct: Optional[float] = None
    humidity_max_alert_pct: Optional[float] = None
    weight_drop_alert_pct: Optional[float] = Field(None, ge=0.1, le=100)
    weight_drop_window_min: Optional[int] = Field(None, ge=1, le=1440)
    sound_alert_multiplier: Optional[float] = Field(None, ge=1.0, le=10.0)


class HiveUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    location: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    tare_weight_kg: Optional[float] = Field(None, ge=0, le=200)
    bee_brood_baseline_kg: Optional[float] = Field(None, ge=0, le=20)
    target_honey_yield_kg: Optional[float] = Field(None, ge=0.1, le=200)
    temp_min_alert_c: Optional[float] = None
    temp_max_alert_c: Optional[float] = None
    humidity_min_alert_pct: Optional[float] = None
    humidity_max_alert_pct: Optional[float] = None
    weight_drop_alert_pct: Optional[float] = None
    weight_drop_window_min: Optional[int] = None
    sound_alert_multiplier: Optional[float] = None


class HivePublic(BaseModel):
    id: int
    owner_id: int
    name: str
    location: Optional[str]
    description: Optional[str]
    is_active: bool
    tare_weight_kg: float
    bee_brood_baseline_kg: float
    target_honey_yield_kg: float
    temp_min_alert_c: Optional[float]
    temp_max_alert_c: Optional[float]
    humidity_min_alert_pct: Optional[float]
    humidity_max_alert_pct: Optional[float]
    weight_drop_alert_pct: Optional[float]
    weight_drop_window_min: Optional[int]
    sound_alert_multiplier: Optional[float]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
