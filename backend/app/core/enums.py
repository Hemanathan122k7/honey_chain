"""
Enumerations shared across the codebase.
"""
from enum import Enum


class UserRole(str, Enum):
    BEEKEEPER = "BEEKEEPER"
    ADMIN = "ADMIN"


class DeviceStatus(str, Enum):
    ONLINE = "ONLINE"
    DELAYED = "DELAYED"
    OFFLINE = "OFFLINE"


class HiveStatus(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class NotificationSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class NotificationStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"


class PredictionTier(str, Enum):
    PRELIMINARY = "PRELIMINARY"
    TRAINED = "TRAINED"
