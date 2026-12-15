"""Percentile of a profile against everybody Sigil has actually scored.

This is distinct from the scoring engine's internal percentiles, which rank
*metrics* against the population prior. This one ranks a finished *rating* or
*stat* against the real scored population, which is what the DATA tab means by
"percentile vs all scored users".
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache_delete, cache_get_json, cache_set_json
from app.core.logging import get_logger
from app.models import ScoreSnapshot
from app.scoring.population import (
    Distribution,
    load_reference_distribution,
    quantiles_from_values,
    store_distribution,
)
from app.scoring.registry import STAT_CODES

log = get_logger("sigil.percentiles")

_CACHE_KEY = "pop:ranks:v1"
_CACHE_TTL = 900  # 15 minutes: leaderboards move slowly

# Below this, a metric's quantiles say more about who happened to be scouted
# than about the population, so the bundled prior is kept instead.
MIN_SAMPLES_PER_METRIC = 30


async def invalidate_population_summary() -> None:
    """Drop the cached summary. Called whenever a snapshot is written."""
    await cache_delete(_CACHE_KEY)


async def population_summary(session: AsyncSession) -> dict[str, Any]:
    """Count and mean of every current snapshot, cached briefly."""
    cached = await cache_get_json(_CACHE_KEY)
    if cached:
        return cached

    columns = [func.count(ScoreSnapshot.id), func.avg(ScoreSnapshot.rating)]
    columns += [func.avg(getattr(ScoreSnapshot, code.lower())) for code in STAT_CODES]

    row = (await session.execute(select(*columns).where(ScoreSnapshot.is_current.is_(True)))).one()

    summary = {
        "count": int(row[0] or 0),
        "mean_rating": round(float(row[1] or 0), 2),
        "mean_stats": {code: round(float(row[2 + i] or 0), 2) for i, code in enumerate(STAT_CODES)},
    }
    await cache_set_json(_CACHE_KEY, summary, _CACHE_TTL)
    return summary


async def rank_against_population(session: AsyncSession, snapshot: ScoreSnapshot) -> dict[str, Any]:
    """Percentile rank of this snapshot's rating and each stat.

    One query per dimension would be seven round trips; instead a single
    aggregate counts, for each column, how many current snapshots sit at or
    below this one's value.
    """
    total_col = func.count(ScoreSnapshot.id)
    rating_col = func.count(1).filter(ScoreSnapshot.rating <= snapshot.rating)
    stat_cols = [
        func.count(1).filter(
            getattr(ScoreSnapshot, code.lower()) <= getattr(snapshot, code.lower())
        )
        for code in STAT_CODES
    ]

    row = (
        await session.execute(
            select(total_col, rating_col, *stat_cols).where(ScoreSnapshot.is_current.is_(True))
        )
    ).one()

    total = int(row[0] or 0)
    if total <= 1:
        # With only this profile scored there is no population to rank against.
        return {
            "population": total,
            "rating": None,
            "stats": dict.fromkeys(STAT_CODES),
            "note": "Not enough scored profiles yet to compute a percentile.",
        }

    def pct(at_or_below: int) -> float:
        return round(max(0.0, min(1.0, (int(at_or_below or 0) - 1) / (total - 1))), 4)

    return {
        "population": total,
        "rating": pct(row[1]),
        "stats": {code: pct(row[2 + i]) for i, code in enumerate(STAT_CODES)},
        "note": None,
    }


async def rating_rank(session: AsyncSession, rating: int) -> dict[str, Any]:
    """Absolute position for a rating, e.g. '#412 of 12,004'."""
    total = int(
        (
            await session.execute(
                select(func.count(ScoreSnapshot.id)).where(ScoreSnapshot.is_current.is_(True))
            )
        ).scalar()
        or 0
    )
    above = int(
        (
            await session.execute(
                select(func.count(ScoreSnapshot.id)).where(
                    ScoreSnapshot.is_current.is_(True), ScoreSnapshot.rating > rating
                )
            )
        ).scalar()
        or 0
    )
    return {"position": above + 1, "total": total}


async def rebuild_distribution(session: AsyncSession) -> Distribution:
    """Recompute percentile breakpoints from every stored snapshot.

    Scores are percentile ranks against the scored population, so this is what
    keeps them honest as that population grows. Until there are
    ``SCORE_MIN_POPULATION`` profiles the bundled prior still wins — ten people
    are not a distribution — but the measured breakpoints are stored from the
    start so the switch-over needs no backfill.
    """
    rows = (
        (
            await session.execute(
                select(ScoreSnapshot.raw_metrics).where(ScoreSnapshot.is_current.is_(True))
            )
        )
        .scalars()
        .all()
    )

    reference = load_reference_distribution()
    samples: dict[str, list[float]] = {metric: [] for metric in reference.breakpoints}

    for metrics in rows:
        if not isinstance(metrics, dict):
            continue
        for metric in samples:
            value = metrics.get(metric)
            if isinstance(value, int | float):
                samples[metric].append(float(value))

    breakpoints = {
        metric: quantiles_from_values(values)
        for metric, values in samples.items()
        if len(values) >= MIN_SAMPLES_PER_METRIC
    }

    distribution = Distribution(
        breakpoints=breakpoints or dict(reference.breakpoints),
        population_size=len(rows),
        source="measured" if breakpoints else "bootstrap-prior",
        version=reference.version,
    )
    await store_distribution(distribution)
    log.info(
        "population_rebuilt",
        population=len(rows),
        metrics=len(breakpoints),
        source=distribution.source,
    )
    return distribution
