"""
Device management repository.
"""
from __future__ import annotations

import secrets
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.iot_device import IotDevice
from app.models.user import User
from app.schemas.device import DeviceRegister, DeviceUpdate
from app.core.enums import UserRole


class DeviceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_device_id_str(self, device_id: str) -> Optional[IotDevice]:
        result = await self.db.execute(
            select(IotDevice).where(IotDevice.device_id == device_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, device_pk: int) -> Optional[IotDevice]:
        result = await self.db.execute(select(IotDevice).where(IotDevice.id == device_pk))
        return result.scalar_one_or_none()

    async def get_by_id_for_user(self, device_pk: int, user: User) -> Optional[IotDevice]:
        stmt = select(IotDevice).where(IotDevice.id == device_pk)
        if user.role != UserRole.ADMIN:
            stmt = stmt.where(IotDevice.owner_id == user.id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_user(self, user: User) -> List[IotDevice]:
        stmt = select(IotDevice)
        if user.role != UserRole.ADMIN:
            stmt = stmt.where(IotDevice.owner_id == user.id)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create(self, data: DeviceRegister, owner_id: int) -> tuple[IotDevice, str]:
        """Returns (device, raw_api_key). Store the hash only."""
        raw_key = secrets.token_urlsafe(32)
        device = IotDevice(
            device_id=data.device_id,
            hive_id=data.hive_id,
            owner_id=owner_id,
            api_key_hash=hash_password(raw_key),
            notes=data.notes,
        )
        self.db.add(device)
        await self.db.flush()
        await self.db.refresh(device)
        return device, raw_key

    async def rotate_key(self, device: IotDevice) -> str:
        """Generate a new API key, update hash. Returns raw key."""
        raw_key = secrets.token_urlsafe(32)
        device.api_key_hash = hash_password(raw_key)
        self.db.add(device)
        await self.db.flush()
        return raw_key

    async def verify_api_key(self, device: IotDevice, raw_key: str) -> bool:
        return verify_password(raw_key, device.api_key_hash)

    async def update(self, device: IotDevice, data: DeviceUpdate) -> IotDevice:
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(device, key, value)
        self.db.add(device)
        await self.db.flush()
        await self.db.refresh(device)
        return device

    async def delete(self, device: IotDevice) -> None:
        await self.db.delete(device)
        await self.db.flush()
