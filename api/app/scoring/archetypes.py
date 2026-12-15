"""Archetype titles, derived from the *shape* of a stat line rather than its
height.

An archetype is not a reward — a Rookie and a Kingpin can both be Review
Paladins. Rules are evaluated in order and the first match wins, so the most
specific patterns are listed first. Every profile gets a title: the final rule
matches unconditionally.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Archetype:
    slug: str
    title: str
    blurb: str
    condition: Callable[[dict[str, int], dict[str, Any]], bool]


def _spread(stats: dict[str, int]) -> int:
    return max(stats.values()) - min(stats.values()) if stats else 0


def _top_stat(stats: dict[str, int]) -> str:
    return max(stats, key=lambda k: stats[k]) if stats else "DRV"


ARCHETYPES: tuple[Archetype, ...] = (
    Archetype(
        "night-coder",
        "Night Coder",
        "More than a third of your public activity lands between 22:00 and 05:00.",
        lambda s, m: (
            float(m.get("late_night_ratio") or 0) >= 0.34
            and int(m.get("events_sampled") or 0) >= 25
        ),
    ),
    Archetype(
        "streak-keeper",
        "Streak Keeper",
        "A streak of 100 days or more, and the consistency to match.",
        lambda s, m: int(m.get("longest_streak") or 0) >= 100,
    ),
    Archetype(
        "review-paladin",
        "Review Paladin",
        "Stealth is your strongest stat: you review far more than you are reviewed.",
        lambda s, m: _top_stat(s) == "STL" and s.get("STL", 0) >= 60,
    ),
    Archetype(
        "merge-master",
        "Merge Master",
        "A high merge rate on a large volume of pull requests into other people's code.",
        lambda s, m: (
            s.get("GUN", 0) >= 70
            and float(m.get("pr_merge_rate") or 0) >= 0.8
            and int(m.get("prs_merged_external") or 0) >= 15
        ),
    ),
    Archetype(
        "bug-slayer",
        "Bug Slayer",
        "Your merged work is dominated by small, surgical fixes.",
        lambda s, m: (
            int(m.get("prs_merged_estimated") or 0) >= 15
            and 0 < int(m.get("pr_median_size") or 0) <= 60
            and s.get("GUN", 0) >= 45
        ),
    ),
    Archetype(
        "polyglot",
        "Polyglot",
        "Five or more languages, each a real share of the code you have written.",
        lambda s, m: int(m.get("language_count") or 0) >= 5,
    ),
    Archetype(
        "architect",
        "Architect",
        "Heist leads your card: you build at scale rather than in breadth.",
        lambda s, m: _top_stat(s) == "HST" and s.get("HST", 0) >= 65,
    ),
    Archetype(
        "crowd-favourite",
        "Crowd Favourite",
        "Reputation outruns the rest of your card by a wide margin.",
        lambda s, m: (
            s.get("RPT", 0) >= 70
            and s["RPT"] - max((v for k, v in s.items() if k != "RPT"), default=0) >= 15
        ),
    ),
    Archetype(
        "weekend-driver",
        "Weekend Driver",
        "Most of your public activity happens on Saturdays and Sundays.",
        lambda s, m: (
            float(m.get("weekend_ratio") or 0) >= 0.45 and int(m.get("events_sampled") or 0) >= 25
        ),
    ),
    Archetype(
        "community-builder",
        "Community Builder",
        "Charisma leads: people file issues, join discussions and sponsor the work.",
        lambda s, m: _top_stat(s) == "CHA" and s.get("CHA", 0) >= 60,
    ),
    Archetype(
        "machine",
        "The Machine",
        "Drive dominates: relentless, sustained output.",
        lambda s, m: _top_stat(s) == "DRV" and s.get("DRV", 0) >= 80,
    ),
    Archetype(
        "all-rounder",
        "All-Rounder",
        "No weak sector — every stat sits within 12 points of the others.",
        lambda s, m: _spread(s) <= 12 and min(s.values(), default=0) >= 45,
    ),
    Archetype(
        "specialist",
        "Specialist",
        "One stat towers over the rest of the card.",
        lambda s, m: _spread(s) >= 35,
    ),
    Archetype(
        "rookie-driver",
        "Fresh Recruit",
        "A new account with the story still ahead of it.",
        lambda s, m: (
            int(m.get("account_age_days") or 0) < 365 or int(m.get("contributions_total") or 0) < 20
        ),
    ),
    Archetype(
        "steady-hand",
        "Steady Hand",
        "A balanced, dependable card.",
        lambda s, m: True,
    ),
)


def archetype_for(stats: dict[str, int], metrics: dict[str, Any]) -> Archetype:
    for archetype in ARCHETYPES:
        try:
            if archetype.condition(stats, metrics):
                return archetype
        except Exception:  # a bad rule must never break scoring
            continue
    return ARCHETYPES[-1]
