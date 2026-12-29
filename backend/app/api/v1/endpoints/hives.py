"""
Hive management endpoints.
"""
from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.repositories.hive_repo import HiveRepository
from app.schemas.hive import HiveCreate, HivePublic, HiveUpdate

router = APIRouter(prefix="/hives", tags=["hives"])


@router.get("", response_model=List[HivePublic])
async def list_hives(
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = HiveRepository(db)
    return await repo.list_for_user(current_user)


@router.post("", response_model=HivePublic, status_code=status.HTTP_201_CREATED)
async def create_hive(
    data: HiveCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = HiveRepository(db)
    return await repo.create(data, owner_id=current_user.id)


@router.get("/{hive_id}", response_model=HivePublic)
async def get_hive(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = HiveRepository(db)
    hive = await repo.get_by_id_for_user(hive_id, current_user)
    if not hive:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hive not found")
    return hive


@router.patch("/{hive_id}", response_model=HivePublic)
async def update_hive(
    hive_id: int,
    data: HiveUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = HiveRepository(db)
    hive = await repo.get_by_id_for_user(hive_id, current_user)
    if not hive:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hive not found")
    return await repo.update(hive, data)


@router.delete("/{hive_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_hive(
    hive_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    repo = HiveRepository(db)
    hive = await repo.get_by_id_for_user(hive_id, current_user)
    if not hive:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hive not found")
    await repo.delete(hive)
