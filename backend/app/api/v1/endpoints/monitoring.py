"""
Monitoring and Notification endpoints.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, verify_hive_ownership
from app.core.enums import HiveStatus, NotificationSeverity, NotificationStatus
from app.db.session import get_db
from app.models.hive import Hive
from app.models.monitoring import HiveMonitoringRecord, Notification
from app.models.sensor_reading import SensorReading
from app.schemas.analytics import MonitoringRecordPublic, NotificationPublic, NotificationUpdate
from app.services.health_engine import evaluate_hive_health

router = APIRouter(tags=["monitoring"])


@router.get("/monitoring/health/{hive_id}", response_model=MonitoringRecordPublic)
async def get_hive_health(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await verify_hive_ownership(hive_id, current_user, db)

    # Fetch latest monitoring record
    res = await db.execute(
        select(HiveMonitoringRecord)
        .where(HiveMonitoringRecord.hive_id == hive_id)
        .order_by(desc(HiveMonitoringRecord.recorded_at))
        .limit(1)
    )
    rec = res.scalar_one_or_none()

    if not rec:
        # Run health check on demand
        hive_res = await db.execute(select(Hive).where(Hive.id == hive_id))
        hive = hive_res.scalar_one_or_none()
        if not hive:
            raise HTTPException(status_code=404, detail="Hive not found")
        await evaluate_hive_health(hive, db)
        await db.commit()

        res = await db.execute(
            select(HiveMonitoringRecord)
            .where(HiveMonitoringRecord.hive_id == hive_id)
            .order_by(desc(HiveMonitoringRecord.recorded_at))
            .limit(1)
        )
        rec = res.scalar_one_or_none()

    if not rec:
        # Return fallback normal state
        return MonitoringRecordPublic(
            id=0,
            hive_id=hive_id,
            status=HiveStatus.NORMAL,
            recorded_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
        )

    return rec


@router.get("/notifications", response_model=List[NotificationPublic])
async def list_notifications(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    severity: Optional[NotificationSeverity] = None,
    notif_status: Optional[NotificationStatus] = Query(None, alias="status"),
    hive_id: Optional[int] = None,
    limit: int = 50,
):
    query = select(Notification).where(Notification.user_id == current_user.id)
    if severity:
        query = query.where(Notification.severity == severity)
    if notif_status:
        query = query.where(Notification.status == notif_status)
    if hive_id:
        query = query.where(Notification.hive_id == hive_id)

    query = query.order_by(desc(Notification.created_at)).limit(limit)
    res = await db.execute(query)
    return list(res.scalars().all())


@router.patch("/notifications/{notif_id}", response_model=NotificationPublic)
async def update_notification(
    notif_id: int,
    data: NotificationUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(Notification).where(
            Notification.id == notif_id,
            Notification.user_id == current_user.id,
        )
    )
    notif = res.scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    notif.status = data.status
    now = datetime.now(timezone.utc)
    if data.status == NotificationStatus.ACKNOWLEDGED and not notif.acknowledged_at:
        notif.acknowledged_at = now
    elif data.status == NotificationStatus.RESOLVED and not notif.resolved_at:
        notif.resolved_at = now

    db.add(notif)
    await db.flush()
    await db.refresh(notif)
    return notif
