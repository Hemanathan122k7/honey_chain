"""
Seed script: creates the first ADMIN user and a demo beekeeper + hive.
Run: python scripts/seed_db.py
"""
from __future__ import annotations

import asyncio
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import UserRole
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal
from app.models.hive import Hive
from app.models.user import User


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        # Admin
        admin = User(
            email="admin@honeychain.local",
            hashed_password=hash_password("Admin1234!"),
            full_name="HoneyChain Admin",
            role=UserRole.ADMIN,
        )
        db.add(admin)

        # Demo beekeeper
        beekeeper = User(
            email="beekeeper@honeychain.local",
            hashed_password=hash_password("Bees1234!"),
            full_name="Demo Beekeeper",
            role=UserRole.BEEKEEPER,
        )
        db.add(beekeeper)
        await db.flush()

        # Demo hive
        hive = Hive(
            owner_id=beekeeper.id,
            name="Hive Alpha",
            location="Garden - North corner",
            description="Primary production hive",
            tare_weight_kg=15.0,
            bee_brood_baseline_kg=1.5,
            target_honey_yield_kg=12.0,
        )
        db.add(hive)
        await db.commit()

    print("✅ Seed complete.")
    print("   Admin:      admin@honeychain.local / Admin1234!")
    print("   Beekeeper:  beekeeper@honeychain.local / Bees1234!")


if __name__ == "__main__":
    asyncio.run(seed())
