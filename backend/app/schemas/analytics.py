"""
Pydantic schemas for monitoring, notifications, predictions, harvests, analytics.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.enums import HiveStatus, NotificationSeverity, NotificationStatus, PredictionTier


# --- Notification Schemas ---
class NotificationPublic(BaseModel):
    id: int
    hive_id: int
    user_id: int
    severity: NotificationSeverity
    status: NotificationStatus
    title: str
    message: str
    explanation: Optional[str] = None
    recommended_action: Optional[str] = None
    alert_type: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class NotificationUpdate(BaseModel):
    status: NotificationStatus


# --- Monitoring Schemas ---
class MonitoringRecordPublic(BaseModel):
    id: int
    hive_id: int
    status: HiveStatus
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    weight_kg: Optional[float] = None
    sound_level: Optional[float] = None
    net_honey_estimate_kg: Optional[float] = None
    explanations: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    recorded_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Prediction Schemas ---
class YieldPredictionPublic(BaseModel):
    id: int
    hive_id: int
    tier: PredictionTier
    model_version: Optional[str] = None
    estimated_honey_kg: Optional[float] = None
    daily_growth_kg: Optional[float] = None
    weekly_growth_kg: Optional[float] = None
    predicted_yield_kg: Optional[float] = None
    expected_harvest_date: Optional[date] = None
    readiness_pct: Optional[float] = None
    confidence_score: Optional[float] = None
    confidence_reason: Optional[str] = None
    mae: Optional[float] = None
    rmse: Optional[float] = None
    training_set_size: Optional[int] = None
    feature_names: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    assumptions: Optional[Dict[str, Any]] = None
    predicted_at: datetime

    model_config = {"from_attributes": True}


# --- Harvest Schemas ---
class HarvestRecordCreate(BaseModel):
    hive_id: int
    harvest_date: date
    quantity_kg: float = Field(..., gt=0)
    notes: Optional[str] = None
    weight_before_kg: Optional[float] = None
    weight_after_kg: Optional[float] = None


class HarvestRecordUpdate(BaseModel):
    harvest_date: Optional[date] = None
    quantity_kg: Optional[float] = Field(None, gt=0)
    notes: Optional[str] = None
    weight_before_kg: Optional[float] = None
    weight_after_kg: Optional[float] = None


class HarvestRecordPublic(BaseModel):
    id: int
    hive_id: int
    recorded_by_id: int
    harvest_date: date
    quantity_kg: float
    notes: Optional[str] = None
    weight_before_kg: Optional[float] = None
    weight_after_kg: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Analytics Schemas ---
class SensorPoint(BaseModel):
    ts: datetime
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    weight_kg: Optional[float] = None
    sound_level: Optional[float] = None
    wifi_rssi: Optional[float] = None
    net_honey_kg: Optional[float] = None


class AnalyticsSeriesResponse(BaseModel):
    hive_id: int
    range: str
    resolution: str
    points: List[SensorPoint]
