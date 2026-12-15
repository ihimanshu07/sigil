"""Rating tiers, shown on the card as a row of stars."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Tier:
    stars: int
    name: str
    min_rating: int
    max_rating: int
    blurb: str

    def contains(self, rating: int) -> bool:
        return self.min_rating <= rating <= self.max_rating


TIERS: tuple[Tier, ...] = (
    Tier(1, "Rookie", 0, 39, "Getting started. Every card begins here."),
    Tier(2, "Hustler", 40, 59, "Shipping steadily and finding a rhythm."),
    Tier(3, "Rising", 60, 74, "Consistent output with work landing beyond your own repos."),
    Tier(4, "Notorious", 75, 89, "Widely felt. Projects, reviews and reputation all carry weight."),
    Tier(5, "Kingpin", 90, 99, "Top of the board. Rare by design."),
)

MAX_STARS = 5


def tier_for(rating: int) -> Tier:
    for tier in TIERS:
        if tier.contains(rating):
            return tier
    return TIERS[-1] if rating > TIERS[-1].max_rating else TIERS[0]


def next_tier(rating: int) -> Tier | None:
    """The tier above the current one, for 'N points to Notorious' copy."""
    current = tier_for(rating)
    for tier in TIERS:
        if tier.stars == current.stars + 1:
            return tier
    return None
