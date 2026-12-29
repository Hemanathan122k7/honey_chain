"""
Sensor readings repository.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sensor_reading import SensorReading


class ReadingRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_latest_for_hive(self, hive_id: int) -> Optional[SensorReading]:
        result = await self.db.execute(
            select(SensorReading)
            .where(SensorReading.hive_id == hive_id)
            .order_by(desc(SensorReading.ts))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_recent_for_hive(self, hive_id: int, limit: int = 100) -> List[SensorReading]:
        result = await self.db.execute(
            select(SensorReading)
            .where(SensorReading.hive_id == hive_id)
            .order_by(desc(SensorReading.ts))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def exists_duplicate(self, device_pk: int, seq: int) -> bool:
        """Check if (device_id FK, seq) already ingested."""
        result = await self.db.execute(
            select(SensorReading.id).where(
                and_(SensorReading.device_id == device_pk, SensorReading.seq == seq)
            )
        )
        return result.scalar_one_or_none() is not None

    async def create(self, reading: SensorReading) -> SensorReading:
        self.db.add(reading)
        await self.db.flush()
        await self.db.refresh(reading)
        return reading

    async def get_in_range(
        self, hive_id: int, start: datetime, end: datetime
    ) -> List[SensorReading]:
        result = await self.db.execute(
            select(SensorReading)
            .where(
                SensorReading.hive_id == hive_id,
                SensorReading.ts >= start,
                SensorReading.ts <= end,
            )
            .order_by(SensorReading.ts)
        )
        return list(result.scalars().all())
