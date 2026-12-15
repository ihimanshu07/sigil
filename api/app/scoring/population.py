"""The scored population, as a set of quantile breakpoints per metric.

Percentile rank needs a distribution to rank against. Storing every raw value
and ranking with SQL would be correct and slow; instead the worker periodically
measures quantiles from ``score_snapshots.raw_metrics`` and caches them. A
lookup is then an interpolation over eleven numbers.

Until enough profiles have been scored (``SCORE_MIN_POPULATION``), the bundled
reference prior in ``data/reference_distribution.json`` is used, so the very
first profile ever scouted still gets a sensible card.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.cache import cache_get_json, cache_set_json
from app.core.config import settings
from app.core.logging import get_logger
from app.scoring.scale import compress, percentile_from_breakpoints

log = get_logger("sigil.population")

POPULATION_CACHE_KEY = "pop:dist:v1"
POPULATION_CACHE_TTL = 86_400
_REFERENCE_PATH = Path(__file__).parent / "data" / "reference_distribution.json"


@dataclass(slots=True)
class Distribution:
    """Quantile breakpoints for every metric, plus where they came from."""

    breakpoints: dict[str, list[float]] = field(default_factory=dict)
    population_size: int = 0
    source: str = "bootstrap-prior"
    version: str = "1.0.0"

    def percentile(self, metric: str, value: Any) -> float:
        """Percentile rank of ``value`` for ``metric``, as 0..1.

        An unknown metric returns 0.0 rather than raising: a new sub-metric
        must never break scoring for profiles scored before it existed.
        """
        try:
            numeric = float(value or 0)
        except (TypeError, ValueError):
            return 0.0

        bps = self.breakpoints.get(metric)
        if not bps:
            log.debug("population_metric_missing", metric=metric)
            return 0.0

        return percentile_from_breakpoints(
            compress(metric, numeric), [compress(metric, b) for b in bps]
        )

    @property
    def is_reference(self) -> bool:
        return self.source == "bootstrap-prior"

    def as_dict(self) -> dict[str, Any]:
        return {
            "breakpoints": self.breakpoints,
            "population_size": self.population_size,
            "source": self.source,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Distribution:
        return cls(
            breakpoints={
                k: [float(x) for x in v] for k, v in (payload.get("breakpoints") or {}).items()
            },
            population_size=int(payload.get("population_size") or 0),
            source=str(payload.get("source") or "bootstrap-prior"),
            version=str(payload.get("version") or "1.0.0"),
        )


_reference: Distribution | None = None


def load_reference_distribution() -> Distribution:
    """The bundled prior. Parsed once and shared."""
    global _reference
    if _reference is None:
        with _REFERENCE_PATH.open(encoding="utf-8") as fh:
            _reference = Distribution.from_dict(json.load(fh))
    return _reference


async def get_distribution() -> Distribution:
    """The live distribution: measured if we have enough data, else the prior."""
    cached = await cache_get_json(POPULATION_CACHE_KEY)
    if cached:
        dist = Distribution.from_dict(cached)
        if dist.population_size >= settings.score_min_population and dist.breakpoints:
            return dist

    reference = load_reference_distribution()
    if cached:
        # Blend: keep measured breakpoints where we have them, fall back to the
        # prior for metrics the small population has not covered yet.
        measured = Distribution.from_dict(cached)
        merged = dict(reference.breakpoints)
        merged.update(measured.breakpoints)
        return Distribution(
            breakpoints=merged,
            population_size=measured.population_size,
            source="blended-prior",
            version=reference.version,
        )
    return reference


async def store_distribution(dist: Distribution) -> None:
    await cache_set_json(POPULATION_CACHE_KEY, dist.as_dict(), POPULATION_CACHE_TTL)


def quantiles_from_values(values: list[float], buckets: int = 10) -> list[float]:
    """Evenly spaced quantile breakpoints (p0..p100) from observed values."""
    clean = sorted(float(v) for v in values if v is not None)
    if not clean:
        return []
    out: list[float] = []
    last = len(clean) - 1
    for i in range(buckets + 1):
        position = i / buckets * last
        lo = int(position)
        hi = min(lo + 1, last)
        frac = position - lo
        out.append(clean[lo] + (clean[hi] - clean[lo]) * frac)
    return out
