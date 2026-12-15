"""The scoring engine.

Takes normalised metrics plus a population distribution and returns one
``ScoreCard``: six stats, an overall rating, a tier, an archetype, and the full
working behind every number. It computes and explains; persisting the result is
somebody else's job.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.scoring.archetypes import archetype_for
from app.scoring.base import SCORE_MAX, SCORE_MIN, StatResult
from app.scoring.population import Distribution, load_reference_distribution
from app.scoring.registry import ENGINE_VERSION, STAT_MODULES
from app.scoring.tiers import next_tier, tier_for


@dataclass(slots=True)
class ScoreCard:
    """Everything a card, the DATA tab and the league need."""

    login: str
    rating: int
    tier: str
    tier_stars: int
    tier_blurb: str
    archetype: str
    archetype_slug: str
    archetype_blurb: str
    stats: dict[str, int] = field(default_factory=dict)
    stat_details: dict[str, Any] = field(default_factory=dict)
    percentiles: dict[str, float] = field(default_factory=dict)
    penalties: dict[str, Any] = field(default_factory=dict)
    weights: dict[str, float] = field(default_factory=dict)
    languages: dict[str, Any] = field(default_factory=dict)
    raw_metrics: dict[str, Any] = field(default_factory=dict)
    engine_version: str = ENGINE_VERSION
    population_size: int = 0
    population_source: str = "bootstrap-prior"
    computed_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    points_to_next_tier: int | None = None
    next_tier_name: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["computed_at"] = self.computed_at.isoformat()
        return payload


def _rating_from(stats: dict[str, int], weights: dict[str, float]) -> int:
    """Weighted mean of the six stats, rounded to the card scale.

    Weights come from configuration and are normalised to sum to 1, so an
    operator can retune the balance without touching this function.
    """
    if not stats:
        return SCORE_MIN
    total_weight = sum(weights.get(code, 0.0) for code in stats)
    if total_weight <= 0:
        return round(sum(stats.values()) / len(stats))
    weighted = sum(score * weights.get(code, 0.0) for code, score in stats.items())
    return round(min(float(SCORE_MAX), max(float(SCORE_MIN), weighted / total_weight)))


def score_profile(
    metrics: dict[str, Any],
    dist: Distribution | None = None,
    *,
    computed_at: datetime | None = None,
) -> ScoreCard:
    """Run every registered stat module and assemble the card."""
    distribution = dist or load_reference_distribution()
    weights = settings.normalised_stat_weights

    results: dict[str, StatResult] = {}
    for stat in STAT_MODULES:
        results[stat.code] = stat.compute(metrics, distribution)

    stats = {code: result.score for code, result in results.items()}
    rating = _rating_from(stats, weights)

    tier = tier_for(rating)
    upcoming = next_tier(rating)
    archetype = archetype_for(stats, metrics)

    # Stat-level percentile: the mean of its sub-metric percentiles, which is
    # what the DATA tab shows next to each stat.
    percentiles: dict[str, float] = {}
    for code, result in results.items():
        subs = result.sub_metrics
        if subs:
            total_w = sum(s.weight for s in subs) or 1.0
            percentiles[code] = round(sum(s.percentile * s.weight for s in subs) / total_w, 4)
        else:
            percentiles[code] = 0.0
    percentiles["OVERALL"] = round(
        sum(percentiles[c] * weights.get(c, 0.0) for c in stats) / (sum(weights.values()) or 1), 4
    )

    penalties = {
        code: {"points": result.penalty, "reasons": result.penalty_reasons}
        for code, result in results.items()
        if result.penalty or result.penalty_reasons
    }
    flags = metrics.get("flags") or {}
    if flags:
        penalties["flags"] = flags

    return ScoreCard(
        login=metrics.get("login") or "",
        rating=rating,
        tier=tier.name,
        tier_stars=tier.stars,
        tier_blurb=tier.blurb,
        archetype=archetype.title,
        archetype_slug=archetype.slug,
        archetype_blurb=archetype.blurb,
        stats=stats,
        stat_details={code: result.as_dict() for code, result in results.items()},
        percentiles=percentiles,
        penalties=penalties,
        weights=weights,
        languages={
            "top": metrics.get("top_language"),
            "share": metrics.get("language_share") or {},
            "significant": metrics.get("languages_significant") or [],
            "count": metrics.get("language_count") or 0,
        },
        raw_metrics=_public_metrics(metrics),
        population_size=distribution.population_size,
        population_source=distribution.source,
        computed_at=computed_at or datetime.now(UTC),
        points_to_next_tier=(upcoming.min_rating - rating) if upcoming else None,
        next_tier_name=upcoming.name if upcoming else None,
    )


# Keys dropped from the stored snapshot: either duplicated elsewhere or too
# bulky to be worth keeping per snapshot.
_EXCLUDED_METRICS = frozenset(
    {"language_bytes", "language_repos", "hour_histogram", "weekly_totals", "bio", "avatar_url"}
)


def _public_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    """The metric set stored on the snapshot and served by the API.

    Everything here is already public on github.com; nothing private is
    retained even when a user has opted in to private contribution counts
    (only the aggregate count is kept, never repository names).
    """
    return {k: v for k, v in metrics.items() if k not in _EXCLUDED_METRICS}
