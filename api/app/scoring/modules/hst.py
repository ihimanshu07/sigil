"""HST — Heist.

Scale and ambition. Small scripts are fine; this stat is about whether you
have also built something substantial, in more than one language, across more
than one codebase.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "HST"
NAME = "Heist"
TAGLINE = "Scale, ambition and breadth"
DESCRIPTION = (
    "Heist measures the size of what you take on: the depth of your largest "
    "project, how many substantial repositories you keep, how many languages "
    "you write at least 3% of your code in, and how many separate codebases you "
    "worked in this year. Empty placeholder repositories are not counted."
)
MEASURES = [
    "Largest project by repository size",
    "Commits in your deepest repository",
    "Substantial repositories owned",
    "Languages above 3% of code written",
    "Distinct codebases contributed to",
]

WEIGHTS = {
    "disk_usage_max_kb": 0.24,
    "commits_in_top_repo": 0.22,
    "repos_substantial": 0.20,
    "language_count": 0.18,
    "repos_contributed_to": 0.16,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    values = {k: float(metrics.get(k) or 0) for k in WEIGHTS}

    labels = {
        "disk_usage_max_kb": ("Largest project", "KB", "Size on disk of your biggest repository."),
        "commits_in_top_repo": (
            "Deepest history",
            "commits",
            "Commits on the default branch of your deepest repo.",
        ),
        "repos_substantial": (
            "Substantial repos",
            "",
            "Owned repositories with real content or stars.",
        ),
        "language_count": (
            "Languages",
            "",
            "Languages making up at least 3% of the code you have written.",
        ),
        "repos_contributed_to": (
            "Codebases worked in",
            "",
            "Repositories you do not own but contributed to.",
        ),
    }

    subs: list[SubMetric] = []
    parts: list[tuple[float, float]] = []
    for key, weight in WEIGHTS.items():
        pct = dist.percentile(key, values[key])
        label, unit, note = labels[key]
        display = (
            f"{human_number(values[key] / 1024)} MB"
            if key == "disk_usage_max_kb" and values[key] >= 1024
            else human_number(values[key])
        )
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
    thin = int(flags.get("low_substance_repos") or 0)
    total_repos = int(metrics.get("repo_count") or 0)

    # A profile padded with empty repositories should not read as ambitious.
    if total_repos >= 10 and thin / max(total_repos, 1) > 0.6:
        penalty += score * 0.12
        reasons.append(
            f"{thin} of {total_repos} repositories are empty or near-empty, so Heist "
            "is reduced by 12%."
        )
    if thin:
        reasons.append(f"{thin} empty or near-empty repositories were excluded.")

    return StatResult(
        code=CODE,
        score=clamp_score(score - penalty),
        sub_metrics=subs,
        explanation=(
            f"{int(values['repos_substantial'])} substantial repositories across "
            f"{int(values['language_count'])} languages, the largest holding "
            f"{human_number(values['commits_in_top_repo'])} commits."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=[],
    )
