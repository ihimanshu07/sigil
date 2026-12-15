"""GUN — Gunplay.

Execution under review: pull requests that actually landed, weighted toward
work merged into repositories somebody else owns. Merging into your own
project is a commit with extra steps; merging into a stranger's project means
a maintainer read your code and said yes.
"""

from __future__ import annotations

from typing import Any

from app.scoring.base import StatResult, SubMetric
from app.scoring.population import Distribution
from app.scoring.scale import blend, clamp_score, human_number, to_score

CODE = "GUN"
NAME = "Gunplay"
TAGLINE = "Merged pull requests and landing rate"
DESCRIPTION = (
    "Gunplay measures work that survived review. Merged pull requests count, "
    "open ones do not, and pull requests merged into other people's "
    "repositories count roughly twice as much as merges into your own. It also "
    "looks at your merge rate and whether your changes are a size reviewers "
    "actually accept."
)
MEASURES = [
    "Merged pull requests",
    "Merged into repositories you do not own",
    "Merged into widely used projects (500+ stars)",
    "Merge rate: merged vs closed-unmerged",
    "Change size balance",
]

WEIGHTS = {
    "prs_merged_external": 0.34,
    "prs_merged_estimated": 0.24,
    "prs_merged_popular": 0.16,
    "pr_merge_rate": 0.15,
    "pr_size_balance": 0.11,
}


def compute(metrics: dict[str, Any], dist: Distribution) -> StatResult:
    values = {k: float(metrics.get(k) or 0) for k in WEIGHTS}

    labels = {
        "prs_merged_external": (
            "Merged into others' repos",
            "",
            "Pull requests merged where you are not the owner.",
        ),
        "prs_merged_estimated": ("Merged PRs", "", "All merged pull requests, lifetime."),
        "prs_merged_popular": (
            "Merged into 500+ star repos",
            "",
            "Merges into widely used projects.",
        ),
        "pr_merge_rate": ("Merge rate", "", "Merged as a share of merged plus closed."),
        "pr_size_balance": (
            "Size balance",
            "",
            "How close your median change is to a reviewable size.",
        ),
    }

    subs: list[SubMetric] = []
    parts: list[tuple[float, float]] = []
    for key, weight in WEIGHTS.items():
        pct = dist.percentile(key, values[key])
        label, unit, note = labels[key]
        display = (
            f"{values[key]:.0%}"
            if key in ("pr_merge_rate", "pr_size_balance")
            else human_number(values[key])
        )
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

    penalty = 0.0
    reasons: list[str] = []
    merged = values["prs_merged_estimated"]
    opened = float(metrics.get("prs_total") or 0)

    # A wall of pull requests that nobody merged is noise, not contribution.
    if opened >= 20 and merged / max(opened, 1) < 0.2:
        penalty += score * 0.20
        reasons.append(
            "Fewer than one in five of your pull requests were merged, so Gunplay "
            "is reduced by 20%."
        )

    median_size = int(metrics.get("pr_median_size") or 0)
    if merged >= 10 and 0 < median_size <= 2:
        penalty += score * 0.10
        reasons.append(
            "Most merged changes are one or two lines, which reads as typo fixes "
            "rather than features; Gunplay is reduced by 10%."
        )

    notes = []
    if metrics.get("prs_sampled") and opened > metrics["prs_sampled"]:
        notes.append(
            f"Merge rate measured on your {metrics['prs_sampled']} most recent pull "
            f"requests and projected across all {human_number(opened)}."
        )

    return StatResult(
        code=CODE,
        score=clamp_score(score - penalty),
        sub_metrics=subs,
        explanation=(
            f"{human_number(merged)} merged pull requests, "
            f"{human_number(values['prs_merged_external'])} of them into repositories you "
            f"do not own, at a {values['pr_merge_rate']:.0%} merge rate."
        ),
        penalty=round(penalty, 2),
        penalty_reasons=reasons,
        notes=notes,
    )
