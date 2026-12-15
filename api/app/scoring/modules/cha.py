"""CHA — Charisma.

Whether a community formed around the work. Other people filing issues on your
repositories is the strongest available signal that something you built is
actually being used; sponsorship and discussions back it up, and account age
provides the context for all of it.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "CHA"
NAME = "Charisma"
TAGLINE = "Community, sponsors and standing"
DESCRIPTION = (
    "Charisma measures whether a community formed around your work: issues "
    "other people opened on your repositories, discussions you started, people "
    "sponsoring you, organizations you belong to, and how long you have been "
    "around. Issues filed by others are weighted most heavily, because nobody "
    "files a bug against software they are not using."
)
MEASURES = [
    "Issues other people opened on your repositories",
    "Sponsors",
    "Discussions you started",
    "Account age",
    "Public gists and organizations",
]

WEIGHTS = {
    "foreign_issues_on_own_repos": 0.34,
    "sponsors": 0.18,
    "discussions_started": 0.16,
    "account_age_years": 0.18,
    "gists": 0.08,
    "organizations_count": 0.06,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    values = {k: float(metrics.get(k) or 0) for k in WEIGHTS}

    labels = {
        "foreign_issues_on_own_repos": (
            "Issues from others",
            "",
            "Issues opened on your repositories by other people.",
        ),
        "sponsors": ("Sponsors", "", "People sponsoring you through GitHub Sponsors."),
        "discussions_started": ("Discussions started", "", "Discussion threads you opened."),
        "account_age_years": ("Account age", "years", "Time since you joined GitHub."),
        "gists": ("Public gists", "", "Snippets you published."),
        "organizations_count": ("Organizations", "", "Public organization memberships."),
    }

    subs: list[SubMetric] = []
    parts: list[tuple[float, float]] = []
    for key, weight in WEIGHTS.items():
        pct = dist.percentile(key, values[key])
        label, unit, note = labels[key]
        display = f"{values[key]:.1f}" if key == "account_age_years" else human_number(values[key])
        subs.append(
            SubMetric(
                key=key,
                label=label,
                raw=values[key],
                display=display,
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
    flags = metrics.get("flags") or {}
    if flags.get("thin_history"):
        penalty += score * 0.10
        reasons.append(
            "The account is under six months old, so community signals are "
            "discounted by 10% until there is more history."
        )

    return StatResult(
        code=CODE,
        score=clamp_score(score - penalty),
        sub_metrics=subs,
        explanation=(
            f"{human_number(values['foreign_issues_on_own_repos'])} issues filed by other "
            f"people on your repositories, {int(values['sponsors'])} sponsors, and "
            f"{values['account_age_years']:.1f} years on GitHub."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=[],
    )
