"""
Analytics and historical data endpoints.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, verify_hive_ownership
from app.db.session import get_db
from app.models.hive import Hive
from app.models.sensor_reading import SensorReading, SensorRollup1Hour, SensorRollup1Min
from app.schemas.analytics import AnalyticsSeriesResponse, SensorPoint

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/hives/{hive_id}/readings", response_model=AnalyticsSeriesResponse)
async def get_hive_readings(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    time_range: str = Query("24h", pattern="^(1h|6h|24h|7d|30d|all)$"),
    resolution: Optional[str] = Query(None, pattern="^(raw|1min|1hour)$"),
):
    await verify_hive_ownership(hive_id, current_user, db)

    hive_res = await db.execute(select(Hive).where(Hive.id == hive_id))
    hive = hive_res.scalar_one_or_none()
    if not hive:
        raise HTTPException(status_code=404, detail="Hive not found")

    now = datetime.now(timezone.utc)
    delta_map = {
        "1h": timedelta(hours=1),
        "6h": timedelta(hours=6),
        "24h": timedelta(hours=24),
        "7d": timedelta(days=7),
        "30d": timedelta(days=30),
        "all": timedelta(days=365),
    }
    start_time = now - delta_map.get(time_range, timedelta(hours=24))

    # Auto-select resolution if not specified
    if not resolution:
        if time_range in ("1h", "6h"):
            resolution = "raw"
        elif time_range == "24h":
            resolution = "1min"
        else:
            resolution = "1hour"

    points: List[SensorPoint] = []

    if resolution == "raw":
        res = await db.execute(
            select(SensorReading)
            .where(SensorReading.hive_id == hive_id, SensorReading.ts >= start_time)
            .order_by(SensorReading.ts)
            .limit(1000)
        )
        for r in res.scalars().all():
            net_h = None
            if r.weight_kg is not None:
                net_h = max(0.0, r.weight_kg - hive.tare_weight_kg - hive.bee_brood_baseline_kg)
            points.append(
                SensorPoint(
                    ts=r.ts,
                    temperature_c=r.temperature_c,
                    humidity_pct=r.humidity_pct,
                    weight_kg=r.weight_kg,
                    sound_level=r.sound_level,
                    wifi_rssi=r.wifi_rssi,
                    net_honey_kg=net_h,
                )
            )

    elif resolution == "1min":
        res = await db.execute(
            select(SensorRollup1Min)
            .where(SensorRollup1Min.hive_id == hive_id, SensorRollup1Min.bucket >= start_time)
            .order_by(SensorRollup1Min.bucket)
            .limit(1440)
        )
        for r in res.scalars().all():
            net_h = None
            if r.weight_avg is not None:
                net_h = max(0.0, r.weight_avg - hive.tare_weight_kg - hive.bee_brood_baseline_kg)
            points.append(
                SensorPoint(
                    ts=r.bucket,
                    temperature_c=r.temp_avg,
                    humidity_pct=r.humidity_avg,
                    weight_kg=r.weight_avg,
                    sound_level=r.sound_avg,
                    net_honey_kg=net_h,
                )
            )

    else:  # 1hour
        res = await db.execute(
            select(SensorRollup1Hour)
            .where(SensorRollup1Hour.hive_id == hive_id, SensorRollup1Hour.bucket >= start_time)
            .order_by(SensorRollup1Hour.bucket)
            .limit(720)
        )
        for r in res.scalars().all():
            net_h = None
            if r.weight_avg is not None:
                net_h = max(0.0, r.weight_avg - hive.tare_weight_kg - hive.bee_brood_baseline_kg)
            points.append(
                SensorPoint(
                    ts=r.bucket,
                    temperature_c=r.temp_avg,
                    humidity_pct=r.humidity_avg,
                    weight_kg=r.weight_avg,
                    sound_level=r.sound_avg,
                    net_honey_kg=net_h,
                )
            )

    return AnalyticsSeriesResponse(
        hive_id=hive_id,
        range=time_range,
        resolution=resolution,
        points=points,
    )


@router.get("/hives/{hive_id}/export")
async def export_csv(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await verify_hive_ownership(hive_id, current_user, db)

    res = await db.execute(
        select(SensorReading)
        .where(SensorReading.hive_id == hive_id)
        .order_by(desc(SensorReading.ts))
        .limit(5000)
    )
    readings = res.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Timestamp_UTC", "Sequence", "Temperature_C", "Humidity_Pct", "Weight_Kg", "Sound_Level", "WiFi_RSSI", "FW_Version"])

    for r in readings:
        writer.writerow([
            r.ts.isoformat(),
            r.seq,
            r.temperature_c if r.temperature_c is not None else "",
            r.humidity_pct if r.humidity_pct is not None else "",
            r.weight_kg if r.weight_kg is not None else "",
            r.sound_level if r.sound_level is not None else "",
            r.wifi_rssi if r.wifi_rssi is not None else "",
            r.fw_version or "",
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=hive_{hive_id}_readings.csv"},
    )
