"""
ORM models — IoT devices.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class IotDevice(Base):
    __tablename__ = "iot_devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hive_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("hives.id", ondelete="SET NULL"), index=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    device_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True,
                                            comment="Unique device identifier (e.g. MAC-derived)")
    api_key_hash: Mapped[str] = mapped_column(String(255), nullable=False,
                                               comment="bcrypt hash of the per-device API key")
    fw_version: Mapped[str | None] = mapped_column(String(32))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Calibration stored separately in NVS on device; we keep a copy server-side for reference
    calibration_factor: Mapped[float | None] = mapped_column(Float)
    tare_offset_raw: Mapped[float | None] = mapped_column(Float)

    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_seq: Mapped[int | None] = mapped_column(Integer, comment="Last ingested sequence number")
    total_readings: Mapped[int] = mapped_column(Integer, default=0)
    failed_readings: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    hive: Mapped["Hive | None"] = relationship("Hive", back_populates="devices")
    owner: Mapped["User"] = relationship("User")
    sensor_readings: Mapped[list["SensorReading"]] = relationship("SensorReading", back_populates="device")

    def __repr__(self) -> str:
        return f"<IotDevice device_id={self.device_id} hive_id={self.hive_id}>"
