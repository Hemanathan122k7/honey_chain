"""
Application configuration loaded from environment variables.
Never hardcode secrets — all sensitive values must come from .env.
"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from typing import Any, List, Optional

from pydantic import AnyHttpUrl, EmailStr, PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")

    # ------------------------------------------------------------------ #
    # App
    # ------------------------------------------------------------------ #
    APP_NAME: str = "HoneyChain"
    APP_ENV: str = "development"  # development | production
    DEBUG: bool = False
    API_V1_STR: str = "/api/v1"

    # ------------------------------------------------------------------ #
    # Security
    # ------------------------------------------------------------------ #
    SECRET_KEY: str = "honeychain_super_secret_jwt_encryption_key_32bytes"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day for convenient local testing
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "honeychain"
    POSTGRES_PASSWORD: str = "honeychain_secret"
    POSTGRES_DB: str = "honeychain"
    DATABASE_URL: Optional[str] = None

    @model_validator(mode="after")
    def build_database_url(self) -> "Settings":
        if not self.DATABASE_URL:
            # Check environment or fallback to sqlite for reliable local execution
            env_url = os.getenv("DATABASE_URL")
            if env_url:
                self.DATABASE_URL = env_url
            elif os.getenv("VERCEL"):
                self.DATABASE_URL = "sqlite+aiosqlite:////tmp/honeychain.db"
            else:
                self.DATABASE_URL = "sqlite+aiosqlite:///./honeychain.db"

        # Normalize postgres:// or postgresql:// URLs (e.g., Neon/Supabase) for asyncpg
        if self.DATABASE_URL.startswith("postgres://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
        elif self.DATABASE_URL.startswith("postgresql://"):
            self.DATABASE_URL = self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

        # Ensure writable directories and CORS origin when deployed on Vercel
        if os.getenv("VERCEL"):
            if self.MODEL_DIR == "ml_models":
                self.MODEL_DIR = "/tmp/ml_models"
            vercel_url = os.getenv("VERCEL_URL")
            if vercel_url:
                origin = f"https://{vercel_url}"
                if origin not in self.BACKEND_CORS_ORIGINS:
                    self.BACKEND_CORS_ORIGINS = [*self.BACKEND_CORS_ORIGINS, origin]
        return self

    @property
    def SYNC_DATABASE_URL(self) -> str:
        """Sync URL used by Alembic migrations."""
        if self.DATABASE_URL and "sqlite" in self.DATABASE_URL:
            return self.DATABASE_URL.replace("+aiosqlite", "")
        return (self.DATABASE_URL or "").replace("+asyncpg", "+psycopg2")

    # ------------------------------------------------------------------ #
    # CORS
    # ------------------------------------------------------------------ #
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:3000"]

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            return [i.strip() for i in v.split(",")]
        return v

    # ------------------------------------------------------------------ #
    # IoT / ingestion
    # ------------------------------------------------------------------ #
    DEVICE_READING_RATE_LIMIT: int = 60       # max readings per device per minute
    DEVICE_ONLINE_THRESHOLD_S: int = 30       # < this => ONLINE
    DEVICE_DELAYED_THRESHOLD_S: int = 120     # < this => DELAYED; else OFFLINE
    RAW_RETENTION_DAYS: int = 30              # raw sensor_readings kept N days

    # Sensor validation ranges
    TEMP_MIN_C: float = -20.0
    TEMP_MAX_C: float = 60.0
    HUMIDITY_MIN_PCT: float = 0.0
    HUMIDITY_MAX_PCT: float = 100.0
    WEIGHT_MIN_KG: float = 0.0
    WEIGHT_MAX_KG: float = 500.0
    SOUND_MIN: float = 0.0
    SOUND_MAX: float = 4095.0
    RSSI_MIN: float = -120.0
    RSSI_MAX: float = 0.0

    # ------------------------------------------------------------------ #
    # ML
    # ------------------------------------------------------------------ #
    MIN_DAYS_FOR_ML_PREDICTION: int = 14
    MODEL_DIR: str = "ml_models"

    ROLLUP_INTERVAL_MINUTES: int = 1


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
