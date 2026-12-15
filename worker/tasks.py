"""Background jobs.

Everything here is work the API refuses to do inline, for one of two reasons:
it costs GitHub quota (refreshing a profile) or it touches every row (weekly
snapshots, the population distribution, closing a season). Each task opens its
own database session, logs what it did, and never raises into the worker — a
failed job is logged and retried on its next schedule rather than taking the
process down.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from app.core.db import session_scope
from app.core.logging import get_logger
from app.models import GitHubProfile
from app.services import league, percentiles, scout

log = get_logger("sigil.worker")

# How many profiles one scheduled sweep will touch. Keeps a weekly job from
# spending the whole GitHub quota in one minute.
REFRESH_BATCH = 50


async def refresh_profile(ctx: dict[str, Any], login: str) -> dict[str, Any]:
    """Re-scout one profile. Queued by the API when a card is served stale."""
    try:
        async with session_scope() as session:
            result = await scout.scout(session, login, force=True, source="worker")
            log.info(
                "worker_refreshed",
                login=login,
                rating=result.snapshot.rating,
                job=ctx.get("job_id"),
            )
            return {"login": login, "rating": result.snapshot.rating}
    except Exception as exc:
        log.warning("worker_refresh_failed", login=login, error=str(exc))
        return {"login": login, "error": str(exc)}


async def refresh_stale_profiles(ctx: dict[str, Any]) -> dict[str, Any]:
    """Re-scout the profiles whose cards have gone stale, oldest first."""
    refreshed = 0
    failed = 0
    async with session_scope() as session:
        logins = await scout.stale_logins(session, limit=REFRESH_BATCH)

    for login in logins:
        try:
            async with session_scope() as session:
                await scout.scout(session, login, force=True, source="worker")
            refreshed += 1
        except Exception as exc:
            failed += 1
            log.warning("worker_sweep_item_failed", login=login, error=str(exc))

    log.info("worker_sweep_done", candidates=len(logins), refreshed=refreshed, failed=failed)
    return {"candidates": len(logins), "refreshed": refreshed, "failed": failed}


async def recompute_population(ctx: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the percentile breakpoints from every stored snapshot.

    Scores are relative to the population, so this is what keeps "top 10%"
    honest as the population grows.
    """
    async with session_scope() as session:
        distribution = await percentiles.rebuild_distribution(session)
        await percentiles.invalidate_population_summary()
    log.info(
        "worker_population_rebuilt",
        population=distribution.population_size,
        metrics=len(distribution.breakpoints),
    )
    return {
        "population": distribution.population_size,
        "metrics": len(distribution.breakpoints),
    }


async def weekly_snapshot(ctx: dict[str, Any]) -> dict[str, Any]:
    """Make sure every profile has a snapshot in the current ISO week.

    The twelve-week trend on a card is built from these, so a profile nobody
    visited for a month would otherwise have a hole in its history.
    """
    taken = 0
    skipped = 0
    async with session_scope() as session:
        rows = (await session.execute(select(GitHubProfile.login))).scalars().all()

    for login in rows[:REFRESH_BATCH]:
        try:
            async with session_scope() as session:
                # False means this week is already covered — the common case,
                # and the reason this job is cheap to run on a schedule.
                if await scout.ensure_weekly_snapshot(session, login):
                    taken += 1
                else:
                    skipped += 1
        except Exception as exc:
            log.warning("worker_weekly_item_failed", login=login, error=str(exc))

    log.info("worker_weekly_done", profiles=len(rows), snapshots=taken, already_covered=skipped)
    return {"profiles": len(rows), "snapshots": taken, "already_covered": skipped}


async def rollover_season(ctx: dict[str, Any]) -> dict[str, Any]:
    """Close last week's league season and open this week's."""
    async with session_scope() as session:
        closed, opened = await league.rollover(session)
    log.info(
        "worker_season_rollover",
        closed=closed.slug if closed else None,
        opened=opened.slug,
    )
    return {
        "closed": closed.slug if closed else None,
        "opened": opened.slug,
        "at": datetime.now(UTC).isoformat(),
    }
