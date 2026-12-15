"""DRV — Drive.

How much code this person ships, and how reliably. Volume alone is easy to
fake, so volume is only half of it: the rest is whether the work is spread
across the year. A profile with 400 contributions in 50 weeks outscores one
with 400 in a fortnight.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "DRV"
NAME = "Drive"
TAGLINE = "Commit volume and consistency"
DESCRIPTION = (
    "Drive measures how much you ship and how steadily. It reads the last 12 "
    "months of contributions, with each day capped so a single scripted "
    "afternoon cannot inflate it, and rewards an even spread across the year "
    "over short bursts."
)
MEASURES = [
    "Capped contributions over 12 months",
    "Weeks with at least one contribution",
    "Days with at least one contribution",
    "Longest consecutive-day streak",
    "How evenly the work is spread",
]

# Each sub-metric's share of the stat. They need not sum to 1.
WEIGHTS = {
    "contributions_capped": 0.30,
    "active_weeks": 0.26,
    "consistency_index": 0.18,
    "longest_streak": 0.14,
    "active_days": 0.12,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    # Consistency is the inverse of weekly inequality: 1.0 means the work was
    # spread perfectly evenly, 0.0 means it all landed in one week.
    #
    # An empty calendar has zero inequality, which would otherwise read as
    # perfect consistency; with nothing to spread there is nothing to be
    # consistent about, so it scores zero.
    active_weeks = int(metrics.get("active_weeks") or 0)
    consistency = (
        round(1.0 - float(metrics.get("weekly_gini") or 0.0), 4) if active_weeks > 0 else 0.0
    )

    values = {
        "contributions_capped": float(metrics.get("contributions_capped") or 0),
        "active_weeks": float(active_weeks),
        "consistency_index": consistency,
        "longest_streak": float(metrics.get("longest_streak") or 0),
        "active_days": float(metrics.get("active_days") or 0),
    }

    labels = {
        "contributions_capped": ("Contributions (12mo)", "", "Daily total capped at 20."),
        "active_weeks": ("Active weeks", "of 52", "Weeks with at least one contribution."),
        "consistency_index": ("Consistency", "", "How evenly the year's work is spread."),
        "longest_streak": ("Longest streak", "days", "Longest run of consecutive active days."),
        "active_days": ("Active days", "of 365", "Days with at least one contribution."),
    }

    subs: list[SubMetric] = []
    parts: list[tuple[float, float]] = []
    for key, weight in WEIGHTS.items():
        pct = dist.percentile(key, values[key])
        label, unit, note = labels[key]
        display = f"{values[key]:.0%}" if key == "consistency_index" else human_number(values[key])
        subs.append(
            SubMetric(
                key=key,
                label=label,
                raw=round(values[key], 4),
                display=display,
                percentile=pct,
                weight=weight,
                description=note,
                unit=unit,
            )
        )
        parts.append((pct, weight))

    score = to_score(blend(parts))

    # --- anti-gaming -------------------------------------------------------
    penalty = 0.0
    reasons: list[str] = []
    flags = metrics.get("flags") or {}

    if flags.get("burst_pattern"):
        penalty += score * 0.15
        reasons.append(
            "Contributions are concentrated in a few weeks rather than sustained, "
            "so Drive is reduced by 15%."
        )
    discarded = int(flags.get("contributions_discarded_by_cap") or 0)
    if discarded > 0:
        reasons.append(
            f"{human_number(discarded)} contributions above the 20-per-day cap were not counted."
        )

    final = clamp_score(score - penalty)
    notes: list[str] = []
    private = int(metrics.get("contributions_private") or 0)
    if private:
        notes.append(
            f"{human_number(private)} private contributions are visible but not "
            "counted unless you opt in."
        )

    return StatResult(
        code=CODE,
        score=final,
        sub_metrics=subs,
        explanation=(
            f"{human_number(values['contributions_capped'])} counted contributions across "
            f"{int(values['active_weeks'])} active weeks, with a longest streak of "
            f"{int(values['longest_streak'])} days and a consistency of "
            f"{consistency:.0%}."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=notes,
    )
