"""STL — Stealth.

The work nobody tweets about: reviewing other people's code, triaging issues,
answering questions. It is the least visible kind of contribution and the one
most projects depend on, so it gets a stat of its own rather than being folded
into Drive.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "STL"
NAME = "Stealth"
TAGLINE = "Reviews, triage and quiet collaboration"
DESCRIPTION = (
    "Stealth measures the invisible half of open source: code reviews you gave, "
    "issues you triaged, and discussions you answered. None of it shows up on a "
    "contribution graph, which is exactly why it is scored separately."
)
MEASURES = [
    "Pull request reviews given (12 months)",
    "Distinct repositories you reviewed in",
    "Issues opened and triaged (12 months)",
    "Discussion comments written",
]

WEIGHTS = {
    "review_contributions_12mo": 0.42,
    "review_repos_count": 0.24,
    "issue_contributions_12mo": 0.20,
    "discussion_comments": 0.14,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    values = {k: float(metrics.get(k) or 0) for k in WEIGHTS}

    labels = {
        "review_contributions_12mo": (
            "Reviews given",
            "",
            "Pull request reviews you submitted in the last 12 months.",
        ),
        "review_repos_count": (
            "Repos reviewed in",
            "",
            "Distinct repositories where you reviewed code.",
        ),
        "issue_contributions_12mo": (
            "Issues opened",
            "",
            "Issues you opened in the last 12 months.",
        ),
        "discussion_comments": (
            "Discussion replies",
            "",
            "Comments you wrote in GitHub Discussions.",
        ),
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
    reviews = values["review_contributions_12mo"]
    repos = values["review_repos_count"]

    # Hundreds of reviews in a single repository is usually a maintainer
    # rubber-stamping their own CI, not collaboration across a community.
    if reviews >= 100 and repos <= 1:
        penalty += score * 0.15
        reasons.append(
            "All reviews are concentrated in one repository, so Stealth is reduced by 15%."
        )

    notes = []
    if reviews == 0 and values["issue_contributions_12mo"] == 0:
        notes.append(
            "No reviews or issues in the last 12 months. Reviewing a pull request "
            "is the fastest way to move this stat."
        )

    return StatResult(
        code=CODE,
        score=clamp_score(score - penalty),
        sub_metrics=subs,
        explanation=(
            f"{human_number(reviews)} reviews across {int(repos)} repositories, plus "
            f"{human_number(values['issue_contributions_12mo'])} issues and "
            f"{human_number(values['discussion_comments'])} discussion replies."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=notes,
    )
