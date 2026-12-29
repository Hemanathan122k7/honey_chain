"""
Central model registry — import here so Alembic autogenerate sees all tables.
"""
from app.models.user import User
from app.models.hive import Hive
from app.models.iot_device import IotDevice
from app.models.sensor_reading import SensorReading, SensorRollup1Min, SensorRollup1Hour
from app.models.monitoring import (
    HiveMonitoringRecord,
    YieldPrediction,
    HarvestRecord,
    Notification,
)

__all__ = [
    "User",
    "Hive",
    "IotDevice",
    "SensorReading",
    "SensorRollup1Min",
    "SensorRollup1Hour",
    "HiveMonitoringRecord",
    "YieldPrediction",
    "HarvestRecord",
    "Notification",
]
