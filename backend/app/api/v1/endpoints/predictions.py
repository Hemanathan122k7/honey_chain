"""
Yield Prediction endpoints.
"""
from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, verify_hive_ownership
from app.db.session import get_db
from app.ml.prediction_worker import _predict_for_hive
from app.models.hive import Hive
from app.models.monitoring import YieldPrediction
from app.schemas.analytics import YieldPredictionPublic

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("/{hive_id}", response_model=YieldPredictionPublic)
async def get_latest_prediction(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await verify_hive_ownership(hive_id, current_user, db)

    res = await db.execute(
        select(YieldPrediction)
        .where(YieldPrediction.hive_id == hive_id)
        .order_by(desc(YieldPrediction.predicted_at))
        .limit(1)
    )
    pred = res.scalar_one_or_none()

    if not pred:
        # Generate initial prediction on demand
        hive_res = await db.execute(select(Hive).where(Hive.id == hive_id))
        hive = hive_res.scalar_one_or_none()
        if not hive:
            raise HTTPException(status_code=404, detail="Hive not found")
        await _predict_for_hive(hive, db)
        await db.commit()

        res = await db.execute(
            select(YieldPrediction)
            .where(YieldPrediction.hive_id == hive_id)
            .order_by(desc(YieldPrediction.predicted_at))
            .limit(1)
        )
        pred = res.scalar_one_or_none()

    if not pred:
        raise HTTPException(status_code=404, detail="No prediction available yet")

    return pred


@router.post("/{hive_id}/trigger", response_model=YieldPredictionPublic)
async def trigger_prediction(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await verify_hive_ownership(hive_id, current_user, db)

    hive_res = await db.execute(select(Hive).where(Hive.id == hive_id))
    hive = hive_res.scalar_one_or_none()
    if not hive:
        raise HTTPException(status_code=404, detail="Hive not found")

    await _predict_for_hive(hive, db)
    await db.commit()

    res = await db.execute(
        select(YieldPrediction)
        .where(YieldPrediction.hive_id == hive_id)
        .order_by(desc(YieldPrediction.predicted_at))
        .limit(1)
    )
    return res.scalar_one()


@router.get("/{hive_id}/history", response_model=List[YieldPredictionPublic])
async def get_prediction_history(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = 20,
):
    await verify_hive_ownership(hive_id, current_user, db)

    res = await db.execute(
        select(YieldPrediction)
        .where(YieldPrediction.hive_id == hive_id)
        .order_by(desc(YieldPrediction.predicted_at))
        .limit(limit)
    )
    return list(res.scalars().all())
