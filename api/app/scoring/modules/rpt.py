"""RPT — Reputation.

Stars, forks and followers. All three are power-law distributed, so all three
are log-compressed before ranking: the jump from 10 stars to 100 moves this
stat about as much as the jump from 1,000 to 10,000.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "RPT"
NAME = "Reputation"
TAGLINE = "Stars, forks and followers"
DESCRIPTION = (
    "Reputation is the only stat measuring what other people did rather than "
    "what you did. Stars, forks and followers all follow a power law, so each "
    "is compressed logarithmically before ranking — every tenfold increase is "
    "worth the same step, which keeps a handful of famous accounts from "
    "flattening everyone else."
)
MEASURES = [
    "Total stars across owned repositories",
    "Stars on your most popular repository",
    "Total forks",
    "Followers",
]

WEIGHTS = {
    "stars_total": 0.32,
    "stars_max": 0.26,
    "followers": 0.24,
    "forks_total": 0.18,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    values = {k: float(metrics.get(k) or 0) for k in WEIGHTS}

    labels = {
        "stars_total": ("Stars", "", "Total stars across repositories you own."),
        "stars_max": ("Top repo stars", "", "Stars on your most popular repository."),
        "followers": ("Followers", "", "People following you on GitHub."),
        "forks_total": ("Forks", "", "Times your repositories were forked."),
    }

    subs: list[SubMetric] = []
    parts: list[tuple[float, float]] = []
    for key, weight in WEIGHTS.items():
        pct = dist.percentile(key, values[key])
        label, unit, note = labels[key]
        subs.append(
            SubMetric(
                key=key,
                label=label,
                raw=values[key],
                display=human_number(values[key]),
                percentile=pct,
                weight=weight,
                description=note,
                unit=unit,
            )
        )
        parts.append((pct, weight))

    score = to_score(blend(parts))

    penalty = 0.0
    reasons: list[str] = []
    followers = values["followers"]
    following = float(metrics.get("following") or 0)

    # Follow-for-follow inflates followers without reputation. The signal is a
    # large following count with almost nothing built.
    if following >= 500 and followers < following * 0.5 and values["stars_total"] < 20:
        penalty += score * 0.20
        reasons.append(
            "Follower count looks driven by follow-back activity rather than "
            "published work, so Reputation is reduced by 20%."
        )

    return StatResult(
        code=CODE,
        score=clamp_score(score - penalty),
        sub_metrics=subs,
        explanation=(
            f"{human_number(values['stars_total'])} stars (best repository: "
            f"{human_number(values['stars_max'])}), {human_number(values['forks_total'])} forks "
            f"and {human_number(followers)} followers."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=["Stars, forks and followers are log-scaled before ranking."],
    )
