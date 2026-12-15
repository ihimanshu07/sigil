"""ARQ worker entry point.

Run with ``arq worker.main.WorkerSettings`` — the Docker Compose `worker`
service does exactly that. The API enqueues jobs by name through
``app.tasks.queue.enqueue``; the names here are the contract between them.
"""

from __future__ import annotations

from typing import Any

from arq import cron

from app.core.cache import close_redis
from app.core.config import settings
from app.core.db import dispose_engine
from app.core.logging import configure_logging, get_logger
from app.github.client import close_github_client
from app.tasks.queue import redis_settings
from worker.tasks import (
    recompute_population,
    refresh_profile,
    refresh_stale_profiles,
    rollover_season,
    weekly_snapshot,
)

log = get_logger("sigil.worker")


async def startup(ctx: dict[str, Any]) -> None:
    configure_logging()
    log.info("worker_started", environment=settings.environment)


async def shutdown(ctx: dict[str, Any]) -> None:
    await close_github_client()
    await close_redis()
    await dispose_engine()
    log.info("worker_stopped")


class WorkerSettings:
    """Jobs, schedules and lifecycle for the ARQ worker."""

    functions = [
        refresh_profile,
        refresh_stale_profiles,
        recompute_population,
        weekly_snapshot,
        rollover_season,
    ]

    cron_jobs = [
        # Keep stale cards moving, a batch at a time, through the day.
        cron(refresh_stale_profiles, hour=None, minute={7, 37}, run_at_startup=False),
        # Percentiles shift as the population grows; nightly is often enough.
        cron(recompute_population, hour=3, minute=15),
        # Sunday night, so every profile has a point in the week that is ending.
        cron(weekly_snapshot, weekday=6, hour=23, minute=5),
        # Monday 00:00 UTC: close the week, open the next.
        cron(rollover_season, weekday=0, hour=0, minute=0),
    ]

    on_startup = startup
    on_shutdown = shutdown

    redis_settings = redis_settings()
    max_jobs = 5
    job_timeout = 300
    keep_result = 3600
    health_check_interval = 60
