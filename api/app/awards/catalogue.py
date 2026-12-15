"""The award catalogue and how each one is evaluated.

Like themes and stats, awards are declarative: an award is a row in
``AWARDS`` with a function that, given a scored profile, returns how far along
it is. Progress is always reported, not only unlock state, so a locked award
can show "73 / 100 reviews" and a bar.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class AwardDef:
    slug: str
    name: str
    description: str
    hint: str
    icon: str
    tier: str  # bronze | silver | gold | platinum
    category: str  # drive | collaboration | community | versus | league
    target: float | None
    sort_order: int
    # (metrics, card_context) -> current progress, in the same unit as target.
    progress: Callable[[dict[str, Any], dict[str, Any]], float]


def _m(metrics: dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        return float(metrics.get(key) or default)
    except (TypeError, ValueError):
        return default


def _c(context: dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        return float(context.get(key) or default)
    except (TypeError, ValueError):
        return default


AWARDS: tuple[AwardDef, ...] = (
    AwardDef(
        slug="first-blood",
        name="First Blood",
        description="Land your first merged pull request.",
        hint="Open a pull request on any repository and get it merged.",
        icon="target",
        tier="bronze",
        category="collaboration",
        target=1,
        sort_order=10,
        progress=lambda m, c: min(1.0, _m(m, "prs_merged_estimated")),
    ),
    AwardDef(
        slug="outsider",
        name="Outsider",
        description="Get 10 pull requests merged into repositories you do not own.",
        hint="Contribute to somebody else's project — that is what this one counts.",
        icon="arrow-out",
        tier="silver",
        category="collaboration",
        target=10,
        sort_order=20,
        progress=lambda m, c: _m(m, "prs_merged_external"),
    ),
    AwardDef(
        slug="century-streak",
        name="Century",
        description="Keep a 100-day contribution streak.",
        hint="Contribute on 100 consecutive days. Your longest run so far counts.",
        icon="flame",
        tier="gold",
        category="drive",
        target=100,
        sort_order=30,
        progress=lambda m, c: _m(m, "longest_streak"),
    ),
    AwardDef(
        slug="year-round",
        name="Year Round",
        description="Contribute in at least 40 separate weeks of the last year.",
        hint="Steadiness beats intensity. Forty active weeks unlocks this.",
        icon="calendar",
        tier="silver",
        category="drive",
        target=40,
        sort_order=40,
        progress=lambda m, c: _m(m, "active_weeks"),
    ),
    AwardDef(
        slug="polyglot",
        name="Polyglot",
        description="Write at least 3% of your code in five or more languages.",
        hint="Trace amounts do not count — a language needs 3% of your written code.",
        icon="languages",
        tier="silver",
        category="drive",
        target=5,
        sort_order=50,
        progress=lambda m, c: _m(m, "language_count"),
    ),
    AwardDef(
        slug="reviewer",
        name="Reviewer",
        description="Give 100 pull request reviews.",
        hint="Reviews from the last 12 months count toward this.",
        icon="eye",
        tier="gold",
        category="collaboration",
        target=100,
        sort_order=60,
        progress=lambda m, c: _m(m, "review_contributions_12mo"),
    ),
    AwardDef(
        slug="triage-crew",
        name="Triage Crew",
        description="Open or triage 50 issues in a year.",
        hint="Filing good issues is contribution too.",
        icon="list-checks",
        tier="bronze",
        category="collaboration",
        target=50,
        sort_order=70,
        progress=lambda m, c: _m(m, "issue_contributions_12mo"),
    ),
    AwardDef(
        slug="thousand-stars",
        name="Thousand Stars",
        description="Collect 1,000 stars across the repositories you own.",
        hint="Stars on repositories you own are summed.",
        icon="star",
        tier="gold",
        category="community",
        target=1000,
        sort_order=80,
        progress=lambda m, c: _m(m, "stars_total"),
    ),
    AwardDef(
        slug="in-use",
        name="In Use",
        description="Have 25 issues opened on your repositories by other people.",
        hint="Nobody files a bug against software they are not using.",
        icon="message",
        tier="silver",
        category="community",
        target=25,
        sort_order=90,
        progress=lambda m, c: _m(m, "foreign_issues_on_own_repos"),
    ),
    AwardDef(
        slug="sponsored",
        name="Sponsored",
        description="Be sponsored by at least one person through GitHub Sponsors.",
        hint="Enable GitHub Sponsors on your account.",
        icon="heart",
        tier="gold",
        category="community",
        target=1,
        sort_order=100,
        progress=lambda m, c: _m(m, "sponsors"),
    ),
    AwardDef(
        slug="notorious",
        name="Notorious",
        description="Reach a rating of 75 — the four-star tier.",
        hint="Raise your overall rating to 75.",
        icon="shield",
        tier="gold",
        category="league",
        target=75,
        sort_order=110,
        progress=lambda m, c: _c(c, "rating"),
    ),
    AwardDef(
        slug="kingpin",
        name="Kingpin",
        description="Reach a rating of 90 — the five-star tier.",
        hint="Only the top of the board gets here.",
        icon="crown",
        tier="platinum",
        category="league",
        target=90,
        sort_order=120,
        progress=lambda m, c: _c(c, "rating"),
    ),
    AwardDef(
        slug="rival-slayer",
        name="Rival Slayer",
        description="Win five head-to-head races.",
        hint="Race a rival from your card and win five times.",
        icon="swords",
        tier="silver",
        category="versus",
        target=5,
        sort_order=130,
        progress=lambda m, c: _c(c, "versus_wins"),
    ),
    AwardDef(
        slug="clean-sweep",
        name="Clean Sweep",
        description="Win a head-to-head race taking all six sectors.",
        hint="Beat a rival on every one of the six stats in a single race.",
        icon="trophy",
        tier="gold",
        category="versus",
        target=1,
        sort_order=140,
        progress=lambda m, c: _c(c, "clean_sweeps"),
    ),
    AwardDef(
        slug="rising-star",
        name="Rising Star",
        description="Gain 10 rating points in a single week.",
        hint="Your biggest one-week rating gain counts.",
        icon="trending-up",
        tier="silver",
        category="league",
        target=10,
        sort_order=150,
        progress=lambda m, c: _c(c, "best_weekly_gain"),
    ),
    AwardDef(
        slug="top-ten-country",
        name="Local Hero",
        description="Finish a week in the top 10 of your country's leaderboard.",
        hint="Appear in the top 10 for your country in any weekly season.",
        icon="flag",
        tier="gold",
        category="league",
        target=1,
        sort_order=160,
        progress=lambda m, c: _c(c, "country_top10_weeks"),
    ),
)

AWARDS_BY_SLUG: dict[str, AwardDef] = {a.slug: a for a in AWARDS}


def evaluate(
    metrics: dict[str, Any], context: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Every award's state for one profile, unlocked or not."""
    ctx = context or {}
    results: list[dict[str, Any]] = []

    for award in sorted(AWARDS, key=lambda a: a.sort_order):
        try:
            current = float(award.progress(metrics, ctx))
        except Exception:  # a bad rule must not hide the whole AWARDS tab
            current = 0.0

        target = float(award.target) if award.target else 1.0
        unlocked = current >= target
        results.append(
            {
                "slug": award.slug,
                "name": award.name,
                "description": award.description,
                "hint": award.hint,
                "icon": award.icon,
                "tier": award.tier,
                "category": award.category,
                "target": target,
                "progress": round(min(current, target), 2),
                "progress_ratio": round(min(1.0, current / target), 4) if target else 1.0,
                "unlocked": unlocked,
                "sort_order": award.sort_order,
            }
        )
    return results
