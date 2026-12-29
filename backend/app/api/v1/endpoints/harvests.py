"""
Harvest Records CRUD endpoints.
"""
from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, verify_hive_ownership
from app.db.session import get_db
from app.models.hive import Hive
from app.models.monitoring import HarvestRecord
from app.schemas.analytics import HarvestRecordCreate, HarvestRecordPublic, HarvestRecordUpdate

router = APIRouter(prefix="/harvests", tags=["harvests"])


@router.get("", response_model=List[HarvestRecordPublic])
async def list_harvests(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    hive_id: int | None = None,
):
    query = (
        select(HarvestRecord)
        .join(Hive, HarvestRecord.hive_id == Hive.id)
        .where(Hive.owner_id == current_user.id)
    )
    if hive_id:
        query = query.where(HarvestRecord.hive_id == hive_id)

    query = query.order_by(desc(HarvestRecord.harvest_date))
    res = await db.execute(query)
    return list(res.scalars().all())


@router.post("", response_model=HarvestRecordPublic, status_code=status.HTTP_201_CREATED)
async def create_harvest(
    data: HarvestRecordCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await verify_hive_ownership(data.hive_id, current_user, db)

    record = HarvestRecord(
        hive_id=data.hive_id,
        recorded_by_id=current_user.id,
        harvest_date=data.harvest_date,
        quantity_kg=data.quantity_kg,
        notes=data.notes,
        weight_before_kg=data.weight_before_kg,
        weight_after_kg=data.weight_after_kg,
    )
    db.add(record)
    await db.flush()
    await db.refresh(record)

    # Trigger model retrain / prediction update in background
    from app.ml.prediction_worker import _predict_for_hive
    hive_res = await db.execute(select(Hive).where(Hive.id == data.hive_id))
    hive = hive_res.scalar_one_or_none()
    if hive:
        try:
            await _predict_for_hive(hive, db)
        except Exception:
            pass

    return record


@router.delete("/{harvest_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_harvest(
    harvest_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(
        select(HarvestRecord)
        .join(Hive, HarvestRecord.hive_id == Hive.id)
        .where(HarvestRecord.id == harvest_id, Hive.owner_id == current_user.id)
    )
    record = res.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="Harvest record not found")

    await db.delete(record)
