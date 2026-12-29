"""
API v1 router — aggregates all endpoint sub-routers.
"""
from fastapi import APIRouter

from app.api.v1.endpoints import (
    analytics,
    auth,
    devices,
    harvests,
    hives,
    monitoring,
    predictions,
    readings,
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(hives.router)
api_router.include_router(devices.router)
api_router.include_router(readings.router)
api_router.include_router(monitoring.router)
api_router.include_router(predictions.router)
api_router.include_router(harvests.router)
api_router.include_router(analytics.router)
