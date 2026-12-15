"""Tier boundaries."""

from __future__ import annotations

import itertools

import pytest

from app.scoring.base import SCORE_MAX, SCORE_MIN
from app.scoring.tiers import MAX_STARS, TIERS, next_tier, tier_for


class TestTierTable:
    def test_five_tiers_one_to_five_stars(self):
        assert [t.stars for t in TIERS] == [1, 2, 3, 4, 5]
        assert MAX_STARS == 5

    def test_bands_are_contiguous_and_cover_the_whole_scale(self):
        assert TIERS[0].min_rating == SCORE_MIN
        assert TIERS[-1].max_rating == SCORE_MAX
        for lower, upper in itertools.pairwise(TIERS):
            assert upper.min_rating == lower.max_rating + 1

    def test_names_match_the_specification(self):
        assert [t.name for t in TIERS] == ["Rookie", "Hustler", "Rising", "Notorious", "Kingpin"]

    def test_every_tier_has_a_blurb(self):
        assert all(t.blurb.strip() for t in TIERS)


class TestTierFor:
    @pytest.mark.parametrize(
        ("rating", "stars", "name"),
        [
            (0, 1, "Rookie"),
            (39, 1, "Rookie"),
            (40, 2, "Hustler"),
            (59, 2, "Hustler"),
            (60, 3, "Rising"),
            (74, 3, "Rising"),
            (75, 4, "Notorious"),
            (89, 4, "Notorious"),
            (90, 5, "Kingpin"),
            (99, 5, "Kingpin"),
        ],
    )
    def test_boundaries(self, rating, stars, name):
        tier = tier_for(rating)
        assert (tier.stars, tier.name) == (stars, name)

    def test_every_rating_resolves(self):
        assert all(tier_for(r) is not None for r in range(0, 100))

    def test_out_of_range_is_clamped(self):
        assert tier_for(-5).name == "Rookie"
        assert tier_for(250).name == "Kingpin"


class TestNextTier:
    def test_points_to_the_tier_above(self):
        assert next_tier(72).name == "Notorious"
        assert next_tier(0).name == "Hustler"

    def test_top_tier_has_no_next(self):
        assert next_tier(95) is None

    def test_gap_is_always_positive(self):
        for rating in range(0, 90):
            upcoming = next_tier(rating)
            assert upcoming is not None
            assert upcoming.min_rating - rating > 0
