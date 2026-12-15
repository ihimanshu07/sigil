"""Enqueueing work for the ARQ worker.

The API never blocks on background work: if the queue is unreachable,
``enqueue`` returns False and the caller falls back to doing the job inline or
serving stale data.
"""

from __future__ import annotations

from typing import Any

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("sigil.queue")

_pool: ArqRedis | None = None


def redis_settings() -> RedisSettings:
    return RedisSettings(
        host=settings.redis_host,
        port=settings.redis_port,
        database=settings.redis_db,
    )


async def get_pool() -> ArqRedis:
    global _pool
    if _pool is None:
        _pool = await create_pool(redis_settings())
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
    _pool = None


async def enqueue(task: str, *args: Any, **kwargs: Any) -> bool:
    """Queue a job. Returns False when no queue is reachable.

    A ``_job_id`` is derived from the task and its arguments so the same
    refresh queued twice in quick succession runs once.
    """
    try:
        pool = await get_pool()
        job_id = kwargs.pop("_job_id", None) or f"{task}:{':'.join(str(a) for a in args)}"
        job = await pool.enqueue_job(task, *args, _job_id=job_id, **kwargs)
        if job is None:
            log.debug("queue_job_deduplicated", task=task, job_id=job_id)
            return True
        return True
    except Exception as exc:
        log.info("queue_unavailable", task=task, error=str(exc))
        return False
