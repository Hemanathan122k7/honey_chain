"""
APScheduler background job scheduler.
Wraps async jobs in asyncio.run() since APScheduler uses a thread pool executor.
"""
from __future__ import annotations

import asyncio
import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.core.config import settings

logger = logging.getLogger(__name__)

_scheduler = BackgroundScheduler()


def _run_async(coro_func, *args, **kwargs):
    """Run an async function from a sync context (APScheduler thread)."""
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(coro_func(*args, **kwargs))
    finally:
        loop.close()


def _rollup_job():
    from app.workers.rollup_worker import run_rollups
    _run_async(run_rollups)


def _health_job():
    from app.services.health_engine import run_health_checks
    _run_async(run_health_checks)


def _prediction_job():
    from app.ml.prediction_worker import run_predictions
    _run_async(run_predictions)


def start_scheduler() -> None:
    _scheduler.add_job(
        _rollup_job,
        trigger=IntervalTrigger(minutes=1),
        id="rollup",
        replace_existing=True,
        misfire_grace_time=30,
    )
    _scheduler.add_job(
        _health_job,
        trigger=IntervalTrigger(minutes=1),
        id="health",
        replace_existing=True,
        misfire_grace_time=30,
    )
    _scheduler.add_job(
        _prediction_job,
        trigger=IntervalTrigger(hours=1),
        id="prediction",
        replace_existing=True,
        misfire_grace_time=120,
    )
    _scheduler.start()
    logger.info("Background scheduler started.")


def stop_scheduler() -> None:
    if _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Background scheduler stopped.")
