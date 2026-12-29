"""
Hive repository.
"""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hive import Hive
from app.models.user import User
from app.schemas.hive import HiveCreate, HiveUpdate
from app.core.enums import UserRole


class HiveRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, hive_id: int) -> Optional[Hive]:
        result = await self.db.execute(select(Hive).where(Hive.id == hive_id))
        return result.scalar_one_or_none()

    async def get_by_id_for_user(self, hive_id: int, user: User) -> Optional[Hive]:
        """Returns hive only if the user owns it (or is ADMIN)."""
        stmt = select(Hive).where(Hive.id == hive_id)
        if user.role != UserRole.ADMIN:
            stmt = stmt.where(Hive.owner_id == user.id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(self, user: User) -> List[Hive]:
        stmt = select(Hive)
        if user.role != UserRole.ADMIN:
            stmt = stmt.where(Hive.owner_id == user.id)
        stmt = stmt.order_by(Hive.name)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, data: HiveCreate, owner_id: int) -> Hive:
        hive = Hive(owner_id=owner_id, **data.model_dump())
        self.db.add(hive)
        await self.db.flush()
        await self.db.refresh(hive)
        return hive

    async def update(self, hive: Hive, data: HiveUpdate) -> Hive:
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(hive, key, value)
        self.db.add(hive)
        await self.db.flush()
        await self.db.refresh(hive)
        return hive

    async def delete(self, hive: Hive) -> None:
        await self.db.delete(hive)
        await self.db.flush()
