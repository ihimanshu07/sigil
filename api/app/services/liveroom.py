"""Live race rooms.

Two people watching the same reveal need the same ticks at the same time, and
the API may be running as several processes behind a load balancer — so the
ticks travel over Redis pub/sub rather than living in one process's memory.

Each room has:

* ``live:room:{code}``        a hash holding the race payload and its state,
                              expiring an hour after the race was created
* ``live:chan:{code}``        the pub/sub channel every connected socket reads
* ``live:viewers:{code}``     a counter, so the UI can say "2 watching"

One connection becomes the director (the first to send ``start``); it drives
the tick loop and publishes. Every other connection only reads. If the
director disappears mid-reveal the room keeps whatever was already published,
and the next ``start`` resumes from there.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from app.core.cache import get_redis
from app.core.logging import get_logger

log = get_logger("sigil.liveroom")

ROOM_TTL = 3600
SECTOR_INTERVAL = 0.85


def room_key(code: str) -> str:
    return f"live:room:{code}"


def channel(code: str) -> str:
    return f"live:chan:{code}"


def viewers_key(code: str) -> str:
    return f"live:viewers:{code}"


async def create_room(code: str, payload: dict[str, Any]) -> None:
    """Store the decided race so late joiners get the same numbers."""
    redis = get_redis()
    key = room_key(code)
    await redis.hset(
        key,
        mapping={
            "payload": json.dumps(payload, default=str),
            "revealed": "0",
            "state": "waiting",
        },
    )
    await redis.expire(key, ROOM_TTL)


async def get_room(code: str) -> dict[str, Any] | None:
    data = await get_redis().hgetall(room_key(code))
    if not data or "payload" not in data:
        return None
    return {
        "payload": json.loads(data["payload"]),
        "revealed": int(data.get("revealed") or 0),
        "state": data.get("state") or "waiting",
    }


async def join(code: str) -> int:
    redis = get_redis()
    count = await redis.incr(viewers_key(code))
    await redis.expire(viewers_key(code), ROOM_TTL)
    return int(count)


async def leave(code: str) -> int:
    redis = get_redis()
    count = await redis.decr(viewers_key(code))
    if count <= 0:
        await redis.delete(viewers_key(code))
        return 0
    return int(count)


async def publish(code: str, message: dict[str, Any]) -> None:
    await get_redis().publish(channel(code), json.dumps(message, default=str))


async def subscribe(code: str) -> AsyncIterator[dict[str, Any]]:
    """Yield every message published to the room until the caller stops."""
    pubsub = get_redis().pubsub()
    await pubsub.subscribe(channel(code))
    try:
        async for raw in pubsub.listen():
            if raw.get("type") != "message":
                continue
            try:
                yield json.loads(raw["data"])
            except (json.JSONDecodeError, TypeError):
                continue
    finally:
        await pubsub.unsubscribe(channel(code))
        await pubsub.aclose()


async def claim_director(code: str) -> bool:
    """True for exactly one caller while a reveal is running."""
    redis = get_redis()
    claimed = await redis.set(f"live:director:{code}", "1", nx=True, ex=120)
    return bool(claimed)


async def release_director(code: str) -> None:
    await get_redis().delete(f"live:director:{code}")


async def run_reveal(code: str, total: int) -> None:
    """Publish one sector per interval. Safe to call again after a drop."""
    redis = get_redis()
    key = room_key(code)
    await redis.hset(key, "state", "running")
    try:
        start_at = int((await redis.hget(key, "revealed")) or 0)
        for index in range(start_at, total):
            await asyncio.sleep(SECTOR_INTERVAL)
            await redis.hset(key, "revealed", str(index + 1))
            await redis.expire(key, ROOM_TTL)
            await publish(code, {"type": "sector", "revealed": index + 1, "total": total})
        await redis.hset(key, "state", "finished")
        await publish(code, {"type": "finished", "revealed": total, "total": total})
    except asyncio.CancelledError:
        await redis.hset(key, "state", "paused")
        raise
    except Exception as exc:  # a dropped Redis must not wedge the room
        log.warning("live_reveal_failed", room=code, error=str(exc))
        await publish(code, {"type": "error", "message": "The live reveal stopped."})
    finally:
        await release_director(code)
