"""
FastAPI application factory — updated with lifespan DB init, WebSocket, scheduler.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.enums import UserRole
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, Base, engine
import app.models
from app.models.hive import Hive
from app.models.user import User
from app.websockets.manager import ws_manager
from app.websockets.router import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- 1. Database table initialization ---
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # --- 2. Seed initial admin & demo beekeeper if not present ---
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(User).limit(1))
        if not res.scalar_one_or_none():
            admin = User(
                email="admin@honeychain.com",
                hashed_password=hash_password("Admin1234!"),
                full_name="HoneyChain Admin",
                role=UserRole.ADMIN,
            )
            beekeeper = User(
                email="beekeeper@honeychain.com",
                hashed_password=hash_password("Bees1234!"),
                full_name="Demo Beekeeper",
                role=UserRole.BEEKEEPER,
            )
            db.add_all([admin, beekeeper])
            await db.flush()

            demo_hive = Hive(
                owner_id=beekeeper.id,
                name="Hive Alpha (Main Apiary)",
                location="Garden - North Section",
                description="Primary 10kg load cell monitored apiary hive",
                tare_weight_kg=2.0,
                bee_brood_baseline_kg=0.5,
                target_honey_yield_kg=5.0,
                weight_drop_alert_pct=5.0,
                temp_min_alert_c=32.0,
                temp_max_alert_c=38.0,
            )
            db.add(demo_hive)
            await db.commit()
        else:
            # Update existing hives if still carrying legacy 15kg tare setting
            result = await db.execute(select(Hive))
            for h in result.scalars().all():
                if h.tare_weight_kg == 15.0:
                    h.tare_weight_kg = 2.0
                    h.target_honey_yield_kg = 5.0
                    h.bee_brood_baseline_kg = 0.5
            await db.commit()

    # --- 3. WebSocket state ---
    app.state.ws_bus = ws_manager

    # --- 4. Start background scheduler (local/persistent server only) ---
    is_serverless = bool(os.getenv("VERCEL"))
    if not is_serverless:
        from app.workers.scheduler import start_scheduler, stop_scheduler
        start_scheduler()

    yield

    # --- Shutdown ---
    if not is_serverless:
        stop_scheduler()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # REST routes
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # WebSocket routes
    app.include_router(ws_router)

    @app.get("/health", tags=["health"])
    async def health_check():
        return {"status": "ok", "app": settings.APP_NAME}

    return app


app = create_app()
