"""
Rollup worker — computes 1-min and 1-hour aggregates from raw sensor_readings.
Cross-dialect compatible (PostgreSQL and SQLite).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.hive import Hive
from app.models.sensor_reading import SensorReading, SensorRollup1Hour, SensorRollup1Min

logger = logging.getLogger(__name__)


def _truncate_to_minute(dt: datetime) -> datetime:
    return dt.replace(second=0, microsecond=0)


def _truncate_to_hour(dt: datetime) -> datetime:
    return dt.replace(minute=0, second=0, microsecond=0)


async def _upsert_1min_rollup(db: AsyncSession, hive_id: int, bucket: datetime) -> None:
    bucket_end = bucket + timedelta(minutes=1)
    result = await db.execute(
        select(
            func.avg(SensorReading.temperature_c).label("temp_avg"),
            func.min(SensorReading.temperature_c).label("temp_min"),
            func.max(SensorReading.temperature_c).label("temp_max"),
            func.avg(SensorReading.humidity_pct).label("humidity_avg"),
            func.min(SensorReading.humidity_pct).label("humidity_min"),
            func.max(SensorReading.humidity_pct).label("humidity_max"),
            func.avg(SensorReading.weight_kg).label("weight_avg"),
            func.min(SensorReading.weight_kg).label("weight_min"),
            func.max(SensorReading.weight_kg).label("weight_max"),
            func.avg(SensorReading.sound_level).label("sound_avg"),
            func.max(SensorReading.sound_level).label("sound_max"),
            func.count(SensorReading.id).label("reading_count"),
        ).where(
            and_(
                SensorReading.hive_id == hive_id,
                SensorReading.ts >= bucket,
                SensorReading.ts < bucket_end,
            )
        )
    )
    row = result.one()
    if not row or row.reading_count == 0:
        return

    # Check if record exists
    existing_res = await db.execute(
        select(SensorRollup1Min).where(
            SensorRollup1Min.hive_id == hive_id,
            SensorRollup1Min.bucket == bucket,
        )
    )
    existing = existing_res.scalar_one_or_none()

    if existing:
        existing.temp_avg = row.temp_avg
        existing.temp_min = row.temp_min
        existing.temp_max = row.temp_max
        existing.humidity_avg = row.humidity_avg
        existing.humidity_min = row.humidity_min
        existing.humidity_max = row.humidity_max
        existing.weight_avg = row.weight_avg
        existing.weight_min = row.weight_min
        existing.weight_max = row.weight_max
        existing.sound_avg = row.sound_avg
        existing.sound_max = row.sound_max
        existing.reading_count = row.reading_count
    else:
        new_row = SensorRollup1Min(
            hive_id=hive_id,
            bucket=bucket,
            temp_avg=row.temp_avg,
            temp_min=row.temp_min,
            temp_max=row.temp_max,
            humidity_avg=row.humidity_avg,
            humidity_min=row.humidity_min,
            humidity_max=row.humidity_max,
            weight_avg=row.weight_avg,
            weight_min=row.weight_min,
            weight_max=row.weight_max,
            sound_avg=row.sound_avg,
            sound_max=row.sound_max,
            reading_count=row.reading_count,
        )
        db.add(new_row)


async def _upsert_1hour_rollup(db: AsyncSession, hive_id: int, bucket: datetime) -> None:
    bucket_end = bucket + timedelta(hours=1)
    result = await db.execute(
        select(
            func.avg(SensorReading.temperature_c).label("temp_avg"),
            func.min(SensorReading.temperature_c).label("temp_min"),
            func.max(SensorReading.temperature_c).label("temp_max"),
            func.avg(SensorReading.humidity_pct).label("humidity_avg"),
            func.min(SensorReading.humidity_pct).label("humidity_min"),
            func.max(SensorReading.humidity_pct).label("humidity_max"),
            func.avg(SensorReading.weight_kg).label("weight_avg"),
            func.min(SensorReading.weight_kg).label("weight_min"),
            func.max(SensorReading.weight_kg).label("weight_max"),
            func.avg(SensorReading.sound_level).label("sound_avg"),
            func.max(SensorReading.sound_level).label("sound_max"),
            func.count(SensorReading.id).label("reading_count"),
            func.min(SensorReading.weight_kg).label("weight_first"),
            func.max(SensorReading.weight_kg).label("weight_last"),
        ).where(
            and_(
                SensorReading.hive_id == hive_id,
                SensorReading.ts >= bucket,
                SensorReading.ts < bucket_end,
            )
        )
    )
    row = result.one()
    if not row or row.reading_count == 0:
        return

    weight_delta = None
    if row.weight_first is not None and row.weight_last is not None:
        weight_delta = round(row.weight_last - row.weight_first, 3)

    existing_res = await db.execute(
        select(SensorRollup1Hour).where(
            SensorRollup1Hour.hive_id == hive_id,
            SensorRollup1Hour.bucket == bucket,
        )
    )
    existing = existing_res.scalar_one_or_none()

    if existing:
        existing.temp_avg = row.temp_avg
        existing.temp_min = row.temp_min
        existing.temp_max = row.temp_max
        existing.humidity_avg = row.humidity_avg
        existing.humidity_min = row.humidity_min
        existing.humidity_max = row.humidity_max
        existing.weight_avg = row.weight_avg
        existing.weight_min = row.weight_min
        existing.weight_max = row.weight_max
        existing.sound_avg = row.sound_avg
        existing.sound_max = row.sound_max
        existing.reading_count = row.reading_count
        existing.weight_delta_kg = weight_delta
    else:
        new_row = SensorRollup1Hour(
            hive_id=hive_id,
            bucket=bucket,
            temp_avg=row.temp_avg,
            temp_min=row.temp_min,
            temp_max=row.temp_max,
            humidity_avg=row.humidity_avg,
            humidity_min=row.humidity_min,
            humidity_max=row.humidity_max,
            weight_avg=row.weight_avg,
            weight_min=row.weight_min,
            weight_max=row.weight_max,
            sound_avg=row.sound_avg,
            sound_max=row.sound_max,
            reading_count=row.reading_count,
            weight_delta_kg=weight_delta,
        )
        db.add(new_row)


async def run_rollups() -> None:
    now = datetime.now(timezone.utc)
    minute_buckets = [
        _truncate_to_minute(now - timedelta(minutes=1)),
        _truncate_to_minute(now),
    ]
    hour_bucket = _truncate_to_hour(now - timedelta(hours=1))

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Hive.id).where(Hive.is_active == True))
        hive_ids = [row[0] for row in result.all()]

        for hive_id in hive_ids:
            for bucket in minute_buckets:
                try:
                    await _upsert_1min_rollup(db, hive_id, bucket)
                except Exception as exc:
                    logger.error(f"1-min rollup failed hive={hive_id} bucket={bucket}: {exc}")

            try:
                await _upsert_1hour_rollup(db, hive_id, hour_bucket)
            except Exception as exc:
                logger.error(f"1-hour rollup failed hive={hive_id}: {exc}")

        await db.commit()
