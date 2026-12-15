"""Normalisation maths.

Two ideas do all the work:

**Percentile rank.** A raw metric means nothing on its own — 400 stars is
remarkable for a person and unremarkable for a framework. Every metric is
therefore converted to its rank within the scored population before it is used.

**Log scaling.** Stars, followers and forks follow a power law: the gap from
10 to 100 matters far more than the gap from 10,000 to 10,090. Those metrics
are compressed with ``log1p`` before ranking, which keeps the top of the
distribution from flattening everybody else into a single bucket.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.scoring.base import SCORE_MAX, SCORE_MIN

# Metrics whose population is heavy-tailed, compressed before ranking.
HEAVY_TAILED: frozenset[str] = frozenset(
    {
        "stars_total",
        "stars_max",
        "stars_median",
        "forks_total",
        "forks_max",
        "followers",
        "disk_usage_max_kb",
        "disk_usage_total_kb",
        "commits_in_top_repo",
        "commits_across_repos",
        "foreign_issues_on_own_repos",
        "sponsors",
        "discussion_comments",
        "discussions_started",
        "gists",
        "starred_repositories",
        "prs_merged_estimated",
        "prs_merged_external",
        "prs_merged_popular",
        "review_contributions_12mo",
        "issue_contributions_12mo",
        "repos_contributed_to",
    }
)


def compress(metric: str, value: float) -> float:
    """Apply log compression to heavy-tailed metrics; pass others through."""
    if metric in HEAVY_TAILED:
        return math.log1p(max(0.0, float(value)))
    return float(value)


def percentile_from_breakpoints(value: float, breakpoints: Sequence[float]) -> float:
    """Where ``value`` falls among sorted quantile breakpoints, as 0..1.

    ``breakpoints`` holds evenly spaced quantiles from p0 to p100. Linear
    interpolation inside a bucket keeps the result smooth, so one extra star
    never jumps a score by three points.
    """
    n = len(breakpoints)
    if n == 0:
        return 0.0
    if n == 1:
        return 1.0 if value >= breakpoints[0] else 0.0

    step = 1.0 / (n - 1)
    if value <= breakpoints[0]:
        return 0.0
    if value >= breakpoints[-1]:
        return 1.0

    for i in range(n - 1):
        lo, hi = breakpoints[i], breakpoints[i + 1]
        if lo <= value <= hi:
            span = hi - lo
            within = 0.0 if span <= 0 else (value - lo) / span
            return min(1.0, max(0.0, (i + within) * step))
    return 1.0


def blend(parts: Sequence[tuple[float, float]]) -> float:
    """Weighted mean of ``(percentile, weight)`` pairs, returned as 0..1."""
    total_weight = sum(w for _, w in parts)
    if total_weight <= 0:
        return 0.0
    return sum(p * w for p, w in parts) / total_weight


def to_score(fraction: float) -> int:
    """Map a 0..1 blend onto the 0..99 card scale.

    A mild S-curve pulls the crowded middle of the distribution apart so that
    two profiles one percentile apart do not both read 61, while keeping the
    extremes reachable: a perfect percentile still returns 99.
    """
    f = min(1.0, max(0.0, fraction))
    curved = f**1.08 if f > 0.5 else f * (0.5**0.08)
    # Re-anchor so that f=0 -> 0 and f=1 -> 1 exactly.
    scaled = curved / (1.0**1.08) if f > 0.5 else curved
    return round(SCORE_MIN + (SCORE_MAX - SCORE_MIN) * min(1.0, max(0.0, scaled)))


def clamp_score(value: float) -> int:
    return round(min(float(SCORE_MAX), max(float(SCORE_MIN), value)))


def human_number(value: float) -> str:
    """Compact display form: 1234 -> '1.2k'."""
    v = float(value)
    if abs(v) >= 1_000_000:
        return f"{v / 1_000_000:.1f}M".replace(".0M", "M")
    if abs(v) >= 1_000:
        return f"{v / 1_000:.1f}k".replace(".0k", "k")
    if v == int(v):
        return str(int(v))
    return f"{v:.1f}"
