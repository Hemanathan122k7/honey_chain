"""
Hive health engine — rule-based, explainable alerting.

Rules:
1. Temperature abrupt change (rate over 5-min window)
2. Sudden weight loss (> X% in Y min, using smoothed/filtered values)
3. Abnormal sound vs hive's rolling baseline (last 24 h avg)
4. Missing sensor / stale device (DELAYED / OFFLINE)

Design goals:
- Hysteresis: once alert fires, needs recovery before re-firing
- Cooldown: minimum N seconds between same alert_type per hive
- Explainable: human-readable, hedged language ("may indicate", "possible")
- Never diagnoses disease; only suggests inspection
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from sqlalchemy import select, and_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import DeviceStatus, HiveStatus, NotificationSeverity, NotificationStatus
from app.db.session import AsyncSessionLocal
from app.models.hive import Hive
from app.models.iot_device import IotDevice
from app.models.monitoring import HiveMonitoringRecord, Notification
from app.models.sensor_reading import SensorReading
from app.repositories.reading_repo import ReadingRepository

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cooldown registry (in-process; survives single instance lifetime)
# Key: (hive_id, alert_type) → last fired at
# ---------------------------------------------------------------------------
_cooldown_registry: dict[tuple[int, str], datetime] = {}
ALERT_COOLDOWN_S = 300  # 5 minutes cooldown between same alert type


def _can_fire(hive_id: int, alert_type: str) -> bool:
    key = (hive_id, alert_type)
    last = _cooldown_registry.get(key)
    if last is None:
        return True
    return (datetime.now(timezone.utc) - last).total_seconds() > ALERT_COOLDOWN_S


def _record_fired(hive_id: int, alert_type: str) -> None:
    _cooldown_registry[(hive_id, alert_type)] = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Device status helper
# ---------------------------------------------------------------------------

def compute_device_status(last_seen_at: Optional[datetime]) -> DeviceStatus:
    if last_seen_at is None:
        return DeviceStatus.OFFLINE
    if last_seen_at.tzinfo is None:
        last_seen_at = last_seen_at.replace(tzinfo=timezone.utc)
    age_s = (datetime.now(timezone.utc) - last_seen_at).total_seconds()
    if age_s < settings.DEVICE_ONLINE_THRESHOLD_S:
        return DeviceStatus.ONLINE
    elif age_s < settings.DEVICE_DELAYED_THRESHOLD_S:
        return DeviceStatus.DELAYED
    return DeviceStatus.OFFLINE


# ---------------------------------------------------------------------------
# Moving-average smoothing (simple EMA)
# ---------------------------------------------------------------------------

def ema_smooth(values: List[Optional[float]], alpha: float = 0.3) -> List[Optional[float]]:
    result: List[Optional[float]] = []
    smoothed: Optional[float] = None
    for v in values:
        if v is None:
            result.append(None)
        elif smoothed is None:
            smoothed = v
            result.append(v)
        else:
            smoothed = alpha * v + (1 - alpha) * smoothed
            result.append(round(smoothed, 3))
    return result


# ---------------------------------------------------------------------------
# Health evaluation per hive
# ---------------------------------------------------------------------------

async def evaluate_hive_health(hive: Hive, db: AsyncSession) -> HiveStatus:
    """
    Evaluate the health of a single hive. Creates notifications and a
    monitoring record. Returns the computed HiveStatus.
    """
    now = datetime.now(timezone.utc)
    alerts: List[Tuple[str, NotificationSeverity, str, str, str]] = []
    # (alert_type, severity, title, message, recommended_action)

    reading_repo = ReadingRepository(db)

    # --- Latest reading ---
    latest = await reading_repo.get_latest_for_hive(hive.id)
    latest_temp = latest.temperature_c if latest else None
    latest_hum = latest.humidity_pct if latest else None
    latest_weight = latest.weight_kg if latest else None
    latest_sound = latest.sound_level if latest else None

    # ------------------------------------------------------------------ #
    # Rule 1: Device status (stale/offline)
    # ------------------------------------------------------------------ #
    # Find most recent device for hive
    result = await db.execute(
        select(IotDevice)
        .where(IotDevice.hive_id == hive.id, IotDevice.is_active == True)
        .order_by(desc(IotDevice.last_seen_at))
        .limit(1)
    )
    device = result.scalar_one_or_none()
    dev_status = compute_device_status(device.last_seen_at if device else None)

    if dev_status == DeviceStatus.OFFLINE and _can_fire(hive.id, "device_offline"):
        last_seen = device.last_seen_at.isoformat() if device and device.last_seen_at else "never"
        alerts.append((
            "device_offline",
            NotificationSeverity.CRITICAL,
            f"Device offline — {hive.name}",
            f"No data received from {device.device_id if device else 'any device'} since {last_seen}. "
            "This may indicate a power failure, Wi-Fi outage, or hardware fault.",
            "Check device power supply and Wi-Fi connection. Inspect hive physically if no data after 15 min.",
        ))
        _record_fired(hive.id, "device_offline")

    elif dev_status == DeviceStatus.DELAYED and _can_fire(hive.id, "device_delayed"):
        alerts.append((
            "device_delayed",
            NotificationSeverity.WARNING,
            f"Device delayed — {hive.name}",
            "Data transmission is delayed. Last reading received more than 30 s ago.",
            "Check Wi-Fi signal strength (RSSI). The device may be reconnecting.",
        ))
        _record_fired(hive.id, "device_delayed")

    if dev_status == DeviceStatus.OFFLINE:
        # Can't evaluate sensor rules without data
        status = HiveStatus.CRITICAL
        await _save_monitoring_record(db, hive, status, latest, alerts, now)
        return status

    # ------------------------------------------------------------------ #
    # Rule 2: Temperature abrupt change (rate over 5-min window)
    # ------------------------------------------------------------------ #
    window_start = now - timedelta(minutes=5)
    recent = await reading_repo.get_in_range(hive.id, window_start, now)

    temps = [r.temperature_c for r in recent if r.temperature_c is not None]
    if len(temps) >= 3:
        smoothed = ema_smooth(temps)
        s_valid = [v for v in smoothed if v is not None]
        if s_valid:
            temp_rate = abs(s_valid[-1] - s_valid[0])  # °C change over window
            if temp_rate > 5.0 and _can_fire(hive.id, "temp_abrupt"):
                alerts.append((
                    "temp_abrupt",
                    NotificationSeverity.WARNING,
                    f"Abrupt temperature change — {hive.name}",
                    f"Temperature changed by {temp_rate:.1f}°C in the last 5 minutes "
                    f"(from {s_valid[0]:.1f}°C to {s_valid[-1]:.1f}°C). "
                    "This may indicate swarming activity, ventilation issues, or external disturbance.",
                    "Inspect the hive for signs of swarming or overheating. Check ventilation.",
                ))
                _record_fired(hive.id, "temp_abrupt")

    # Threshold alerts
    if latest_temp is not None:
        t_min = hive.temp_min_alert_c or 32.0
        t_max = hive.temp_max_alert_c or 40.0
        if latest_temp < t_min and _can_fire(hive.id, "temp_low"):
            alerts.append((
                "temp_low",
                NotificationSeverity.WARNING,
                f"Low temperature — {hive.name}",
                f"Temperature {latest_temp:.1f}°C is below threshold {t_min:.1f}°C. "
                "Possible causes: cluster contracting due to cold, missing bees, or sensor placement.",
                "Check insulation and ensure colony strength. Inspect if temperature remains low.",
            ))
            _record_fired(hive.id, "temp_low")
        elif latest_temp > t_max and _can_fire(hive.id, "temp_high"):
            alerts.append((
                "temp_high",
                NotificationSeverity.WARNING,
                f"High temperature — {hive.name}",
                f"Temperature {latest_temp:.1f}°C exceeds threshold {t_max:.1f}°C. "
                "May indicate overheating — bees may be beard clustering or ventilating excessively.",
                "Ensure hive is shaded from direct sun. Check for adequate ventilation.",
            ))
            _record_fired(hive.id, "temp_high")

    # ------------------------------------------------------------------ #
    # Rule 3: Sudden weight loss
    # ------------------------------------------------------------------ #
    drop_pct = hive.weight_drop_alert_pct or 5.0
    drop_window = hive.weight_drop_window_min or 60
    weight_window_start = now - timedelta(minutes=drop_window)
    weight_readings = await reading_repo.get_in_range(hive.id, weight_window_start, now)
    weights = [r.weight_kg for r in weight_readings if r.weight_kg is not None]
    if len(weights) >= 2:
        smoothed_w = ema_smooth(weights, alpha=0.1)  # heavy smoothing to filter noise
        s_w = [v for v in smoothed_w if v is not None]
        if s_w and s_w[0] > 0:
            pct_change = (s_w[-1] - s_w[0]) / s_w[0] * 100
            if pct_change < -drop_pct and _can_fire(hive.id, "weight_drop"):
                severity = NotificationSeverity.CRITICAL if pct_change < -(drop_pct * 2) else NotificationSeverity.WARNING
                alerts.append((
                    "weight_drop",
                    severity,
                    f"Sudden weight loss — {hive.name}",
                    f"Hive weight dropped by {abs(pct_change):.1f}% over {drop_window} minutes "
                    f"(from {s_w[0]:.2f} kg to {s_w[-1]:.2f} kg). "
                    "Possible causes: swarming event, theft, or accidental disturbance. "
                    "Note: rain washing off debris can also cause apparent weight drop.",
                    "Inspect the hive immediately for signs of swarming or vandalism.",
                ))
                _record_fired(hive.id, "weight_drop")

    # ------------------------------------------------------------------ #
    # Rule 4: Abnormal colony activity level (LM393 digital events/3s)
    # LOW: 0 events, MODERATE: 1-10 events, HIGH: >10 events
    # ------------------------------------------------------------------ #
    baseline_start = now - timedelta(hours=24)
    baseline_readings = await reading_repo.get_in_range(hive.id, baseline_start, now)
    sound_values = [r.sound_level for r in baseline_readings if r.sound_level is not None]

    if latest_sound is not None and latest_sound >= 30:
        mean_sound = (sum(sound_values) / len(sound_values)) if sound_values else 0.0
        multiplier = hive.sound_alert_multiplier or 2.0
        is_spike = (mean_sound > 0 and latest_sound > mean_sound * multiplier) or (mean_sound == 0 and latest_sound >= 30)
        if is_spike and _can_fire(hive.id, "sound_abnormal"):
            ratio_desc = f"{latest_sound / mean_sound:.1f}× above 24 h baseline ({mean_sound:.1f}%)" if mean_sound > 0 else "above quiet baseline (0%)"
            alerts.append((
                "sound_abnormal",
                NotificationSeverity.WARNING,
                f"High colony sound activity — {hive.name}",
                f"Current colony acoustic activity ({latest_sound:.0f}% active — HIGH) is {ratio_desc}. "
                "Elevated colony acoustic activity may indicate defensive agitation, swarming preparation, high fanning ventilation, or external disturbance.",
                "Inspect hive entrance for aggressive fanning or flight agitation. Verify queen health and internal cluster status.",
            ))
            _record_fired(hive.id, "sound_abnormal")

    # ------------------------------------------------------------------ #
    # Determine overall status
    # ------------------------------------------------------------------ #
    if any(a[1] == NotificationSeverity.CRITICAL for a in alerts):
        status = HiveStatus.CRITICAL
    elif any(a[1] == NotificationSeverity.WARNING for a in alerts):
        status = HiveStatus.WARNING
    else:
        status = HiveStatus.NORMAL

    # ------------------------------------------------------------------ #
    # Persist notifications
    # ------------------------------------------------------------------ #
    for alert_type, severity, title, message, recommended_action in alerts:
        notif = Notification(
            hive_id=hive.id,
            user_id=hive.owner_id,
            severity=severity,
            status=NotificationStatus.ACTIVE,
            title=title,
            message=message,
            recommended_action=recommended_action,
            alert_type=alert_type,
        )
        db.add(notif)

    # ------------------------------------------------------------------ #
    # Net honey estimate
    # ------------------------------------------------------------------ #
    net_honey = None
    if latest_weight is not None:
        net_honey = max(0.0, latest_weight - hive.tare_weight_kg - hive.bee_brood_baseline_kg)

    await _save_monitoring_record(db, hive, status, latest, alerts, now, net_honey)

    # Push over WebSocket
    from app.websockets.manager import ws_manager
    await ws_manager.publish(hive.id, {
        "type": "status_change",
        "hive_id": hive.id,
        "status": status.value,
        "alerts": len(alerts),
        "ts": now.isoformat(),
    })

    return status


async def _save_monitoring_record(
    db: AsyncSession,
    hive: Hive,
    status: HiveStatus,
    latest: Optional[SensorReading],
    alerts: list,
    recorded_at: datetime,
    net_honey: Optional[float] = None,
) -> None:
    explanations = [a[3] for a in alerts]
    recommendations = [a[4] for a in alerts]
    record = HiveMonitoringRecord(
        hive_id=hive.id,
        status=status,
        temperature_c=latest.temperature_c if latest else None,
        humidity_pct=latest.humidity_pct if latest else None,
        weight_kg=latest.weight_kg if latest else None,
        sound_level=latest.sound_level if latest else None,
        net_honey_estimate_kg=net_honey,
        explanations=explanations if explanations else None,
        recommendations=recommendations if recommendations else None,
        recorded_at=recorded_at,
    )
    db.add(record)


# ---------------------------------------------------------------------------
# Run health checks for all active hives
# ---------------------------------------------------------------------------
async def run_health_checks() -> None:
    """Called by the scheduler every minute."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Hive).where(Hive.is_active == True))
        hives = result.scalars().all()
        for hive in hives:
            try:
                await evaluate_hive_health(hive, db)
            except Exception as exc:
                logger.error(f"Health check failed for hive {hive.id}: {exc}", exc_info=True)
        await db.commit()
