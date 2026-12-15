"""Redis-backed cache helpers.

Used for three different jobs, each with its own key namespace:

* ``gh:``     raw GitHub GraphQL/REST responses, keyed by query hash, with the
              stored ETag so the next fetch can be conditional.
* ``scout:``  computed score snapshots, so a repeat visit is instant.
* ``rl:``     rate-limit counters.
"""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("sigil.cache")

_client: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _client
    if _client is None:
        _client = aioredis.from_url(
            settings.redis_dsn,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=5,
            socket_keepalive=True,
            health_check_interval=30,
        )
    return _client


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


async def cache_get_json(key: str) -> Any | None:
    try:
        raw = await get_redis().get(key)
    except Exception as exc:  # cache must never break a request
        log.warning("cache_get_failed", key=key, error=str(exc))
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


async def cache_set_json(key: str, value: Any, ttl: int) -> None:
    try:
        await get_redis().set(key, json.dumps(value, default=str), ex=ttl)
    except Exception as exc:
        log.warning("cache_set_failed", key=key, error=str(exc))


async def cache_delete(*keys: str) -> None:
    if not keys:
        return
    try:
        await get_redis().delete(*keys)
    except Exception as exc:
        log.warning("cache_delete_failed", error=str(exc))


async def cache_incr(key: str, ttl: int) -> int:
    """Increment a counter, setting the TTL on first write. Returns the count."""
    try:
        r = get_redis()
        pipe = r.pipeline()
        pipe.incr(key)
        pipe.expire(key, ttl, nx=True)
        result = await pipe.execute()
        return int(result[0])
    except Exception as exc:
        log.warning("cache_incr_failed", key=key, error=str(exc))
        return 0  # fail open: a broken cache must not lock everyone out


async def cache_ttl(key: str) -> int:
    try:
        return int(await get_redis().ttl(key))
    except Exception:
        return -1
