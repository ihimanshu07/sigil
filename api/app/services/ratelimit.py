"""Fixed-window rate limiting on Redis.

Two independent budgets apply:

* a general per-IP budget on every API call, to stop scraping;
* a tighter per-IP budget on *scouting*, because each cold scout spends real
  GitHub quota that everybody else shares.

API keys get their own per-key hourly budget instead of the general one.
Counters fail open: if Redis is unreachable the API stays up rather than
locking everybody out.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.core.cache import cache_incr, cache_ttl
from app.core.config import settings
from app.core.errors import RateLimited


@dataclass(frozen=True, slots=True)
class LimitStatus:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int

    def headers(self) -> dict[str, str]:
        out = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
        }
        if not self.allowed:
            out["Retry-After"] = str(max(1, self.retry_after))
        return out


def _bucket(identifier: str) -> str:
    return hashlib.sha256(f"{settings.secret_key}:{identifier}".encode()).hexdigest()[:24]


async def check(
    identifier: str, *, scope: str, limit: int, window_seconds: int, cost: int = 1
) -> LimitStatus:
    """Consume ``cost`` from a window and report what is left."""
    if limit <= 0:
        return LimitStatus(True, limit, limit, 0)

    key = f"rl:{scope}:{_bucket(identifier)}"
    used = await cache_incr(key, window_seconds)
    if cost > 1:
        for _ in range(cost - 1):
            used = await cache_incr(key, window_seconds)

    if used == 0:  # Redis unavailable: fail open.
        return LimitStatus(True, limit, limit, 0)

    remaining = limit - used
    if remaining < 0:
        retry = await cache_ttl(key)
        return LimitStatus(False, limit, 0, retry if retry > 0 else window_seconds)
    return LimitStatus(True, limit, remaining, 0)


async def enforce(
    identifier: str, *, scope: str, limit: int, window_seconds: int, message: str | None = None
) -> LimitStatus:
    status = await check(identifier, scope=scope, limit=limit, window_seconds=window_seconds)
    if not status.allowed:
        raise RateLimited(message, retry_after=status.retry_after, limit=limit)
    return status


async def enforce_general(identifier: str) -> LimitStatus:
    return await enforce(
        identifier,
        scope="general",
        limit=settings.rate_limit_per_ip_per_minute,
        window_seconds=60,
    )


async def enforce_scout(identifier: str) -> LimitStatus:
    return await enforce(
        identifier,
        scope="scout",
        limit=settings.rate_limit_scout_per_ip_per_hour,
        window_seconds=3600,
        message=(
            "You have scouted a lot of profiles this hour. Cached cards still "
            "load — try again shortly."
        ),
    )


async def enforce_api_key(key_id: str, limit: int) -> LimitStatus:
    return await enforce(
        key_id,
        scope="apikey",
        limit=limit or settings.rate_limit_default_api_key_per_hour,
        window_seconds=3600,
        message="This API key has used its hourly quota.",
    )
