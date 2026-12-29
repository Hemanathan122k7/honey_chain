"""
ORM models — raw sensor readings + rollup tables.
Cross-DB compatible primary keys.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime, Float, ForeignKey, Index, Integer, String, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class SensorReading(Base):
    """
    Raw reading ingested from an ESP32 device.
    All sensor columns are nullable — a null means the sensor failed or was absent.
    Never store 0 to represent a missing value.
    """
    __tablename__ = "sensor_readings"
    __table_args__ = (
        Index("ix_sensor_readings_hive_ts", "hive_id", "ts"),
        Index("ix_sensor_readings_device_ts", "device_id", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    hive_id: Mapped[int] = mapped_column(Integer, ForeignKey("hives.id", ondelete="CASCADE"), nullable=False)
    device_id: Mapped[int] = mapped_column(Integer, ForeignKey("iot_devices.id", ondelete="CASCADE"), nullable=False)

    # Device-reported fields
    device_device_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Sensor data — all nullable
    temperature_c: Mapped[float | None] = mapped_column(Float)
    humidity_pct: Mapped[float | None] = mapped_column(Float)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    sound_level: Mapped[float | None] = mapped_column(Float)
    wifi_rssi: Mapped[float | None] = mapped_column(Float)
    fw_version: Mapped[str | None] = mapped_column(String(32))

    # Server-side flags
    is_flagged: Mapped[bool] = mapped_column(Integer, default=False)
    flag_reason: Mapped[str | None] = mapped_column(String(512))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    hive: Mapped["Hive"] = relationship("Hive", back_populates="sensor_readings")
    device: Mapped["IotDevice"] = relationship("IotDevice", back_populates="sensor_readings")

    def __repr__(self) -> str:
        return f"<SensorReading id={self.id} hive_id={self.hive_id} ts={self.ts}>"


class SensorRollup1Min(Base):
    """1-minute aggregated rollup of sensor data per hive."""
    __tablename__ = "sensor_rollup_1min"
    __table_args__ = (
        Index("ix_rollup_1min_hive_bucket", "hive_id", "bucket"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    hive_id: Mapped[int] = mapped_column(Integer, ForeignKey("hives.id", ondelete="CASCADE"), nullable=False)
    bucket: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    temp_avg: Mapped[float | None] = mapped_column(Float)
    temp_min: Mapped[float | None] = mapped_column(Float)
    temp_max: Mapped[float | None] = mapped_column(Float)
    humidity_avg: Mapped[float | None] = mapped_column(Float)
    humidity_min: Mapped[float | None] = mapped_column(Float)
    humidity_max: Mapped[float | None] = mapped_column(Float)
    weight_avg: Mapped[float | None] = mapped_column(Float)
    weight_min: Mapped[float | None] = mapped_column(Float)
    weight_max: Mapped[float | None] = mapped_column(Float)
    sound_avg: Mapped[float | None] = mapped_column(Float)
    sound_max: Mapped[float | None] = mapped_column(Float)
    reading_count: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SensorRollup1Hour(Base):
    """1-hour aggregated rollup of sensor data per hive."""
    __tablename__ = "sensor_rollup_1hour"
    __table_args__ = (
        Index("ix_rollup_1hour_hive_bucket", "hive_id", "bucket"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    hive_id: Mapped[int] = mapped_column(Integer, ForeignKey("hives.id", ondelete="CASCADE"), nullable=False)
    bucket: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    temp_avg: Mapped[float | None] = mapped_column(Float)
    temp_min: Mapped[float | None] = mapped_column(Float)
    temp_max: Mapped[float | None] = mapped_column(Float)
    humidity_avg: Mapped[float | None] = mapped_column(Float)
    humidity_min: Mapped[float | None] = mapped_column(Float)
    humidity_max: Mapped[float | None] = mapped_column(Float)
    weight_avg: Mapped[float | None] = mapped_column(Float)
    weight_min: Mapped[float | None] = mapped_column(Float)
    weight_max: Mapped[float | None] = mapped_column(Float)
    sound_avg: Mapped[float | None] = mapped_column(Float)
    sound_max: Mapped[float | None] = mapped_column(Float)
    reading_count: Mapped[int] = mapped_column(Integer, default=0)
    weight_delta_kg: Mapped[float | None] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
