"""
ORM models — hives table with per-hive configuration.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Hive(Base):
    __tablename__ = "hives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Identity
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str | None] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Weight calibration
    tare_weight_kg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False,
                                                   comment="Body + frames + equipment weight, kg")
    bee_brood_baseline_kg: Mapped[float] = mapped_column(Float, default=1.5, nullable=False,
                                                          comment="Estimated bee + brood mass baseline, kg")
    target_honey_yield_kg: Mapped[float] = mapped_column(Float, default=10.0,
                                                          comment="Target honey yield for harvest readiness %, kg")

    # Alert thresholds (per-hive overrides)
    temp_min_alert_c: Mapped[float | None] = mapped_column(Float)
    temp_max_alert_c: Mapped[float | None] = mapped_column(Float)
    humidity_min_alert_pct: Mapped[float | None] = mapped_column(Float)
    humidity_max_alert_pct: Mapped[float | None] = mapped_column(Float)
    weight_drop_alert_pct: Mapped[float | None] = mapped_column(Float, default=5.0,
                                                                  comment="% weight drop in alert window triggers WARNING")
    weight_drop_window_min: Mapped[int | None] = mapped_column(Integer, default=60)
    sound_alert_multiplier: Mapped[float | None] = mapped_column(Float, default=2.0,
                                                                   comment="Sound > baseline × multiplier => alert")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    owner: Mapped["User"] = relationship("User", back_populates="hives")
    devices: Mapped[list["IotDevice"]] = relationship("IotDevice", back_populates="hive", lazy="selectin")
    sensor_readings: Mapped[list["SensorReading"]] = relationship("SensorReading", back_populates="hive")
    monitoring_records: Mapped[list["HiveMonitoringRecord"]] = relationship("HiveMonitoringRecord", back_populates="hive")
    yield_predictions: Mapped[list["YieldPrediction"]] = relationship("YieldPrediction", back_populates="hive")
    harvest_records: Mapped[list["HarvestRecord"]] = relationship("HarvestRecord", back_populates="hive")
    notifications: Mapped[list["Notification"]] = relationship("Notification", back_populates="hive")

    def __repr__(self) -> str:
        return f"<Hive id={self.id} name={self.name}>"
