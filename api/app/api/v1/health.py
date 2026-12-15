"""Health and readiness."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.cache import get_redis
from app.core.config import settings
from app.github.client import rate_limit_state
from app.schemas.card import HealthOut

router = APIRouter(tags=["health"])

VERSION = "0.1.0"


@router.get(
    "/health",
    response_model=HealthOut,
    summary="Service health",
    description=(
        "Reports the app plus its two dependencies. Returns 200 even when a "
        "dependency is degraded — the body carries the detail — so a cache "
        "outage does not take the whole service out of the load balancer."
    ),
)
async def health(session: DbSession) -> dict:
    database = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - depends on infrastructure
        database = f"error: {type(exc).__name__}"

    redis_status = "ok"
    try:
        await get_redis().ping()
    except Exception as exc:  # pragma: no cover
        redis_status = f"error: {type(exc).__name__}"

    cards = 0
    if database == "ok":
        from app.services.scout import cards_rated_count

        try:
            cards = await cards_rated_count(session)
        except Exception:  # pragma: no cover
            cards = 0

    overall = "ok" if database == "ok" else "degraded"
    return {
        "status": overall,
        "version": VERSION,
        "environment": settings.environment,
        "database": database,
        "redis": redis_status,
        "github_rate_limit": rate_limit_state.as_dict(),
        "cards_rated": cards,
    }


@router.get("/health/live", summary="Liveness probe")
async def live() -> dict:
    """Process-only check: no dependencies touched."""
    return {"status": "ok"}
