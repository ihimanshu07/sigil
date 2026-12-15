"""Normalisation maths."""

from __future__ import annotations

import math

import pytest

from app.scoring.base import SCORE_MAX, SCORE_MIN
from app.scoring.scale import (
    HEAVY_TAILED,
    blend,
    clamp_score,
    compress,
    human_number,
    percentile_from_breakpoints,
    to_score,
)

BREAKPOINTS = [0, 5, 25, 70, 150, 280, 480, 760, 1150, 1800, 4000]


class TestPercentileFromBreakpoints:
    def test_below_floor_is_zero(self):
        assert percentile_from_breakpoints(-10, BREAKPOINTS) == 0.0

    def test_at_floor_is_zero(self):
        assert percentile_from_breakpoints(0, BREAKPOINTS) == 0.0

    def test_above_ceiling_is_one(self):
        assert percentile_from_breakpoints(10_000, BREAKPOINTS) == 1.0

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(5, 0.1), (25, 0.2), (150, 0.4), (280, 0.5), (1800, 0.9)],
    )
    def test_breakpoints_land_on_their_decile(self, value, expected):
        assert percentile_from_breakpoints(value, BREAKPOINTS) == pytest.approx(expected)

    def test_interpolates_inside_a_bucket(self):
        midpoint = percentile_from_breakpoints(37.5, BREAKPOINTS)  # halfway 25..70
        assert 0.2 < midpoint < 0.3

    def test_is_monotonic(self):
        values = [0, 3, 5, 24, 70, 149, 300, 900, 3999, 40_000]
        ranks = [percentile_from_breakpoints(v, BREAKPOINTS) for v in values]
        assert ranks == sorted(ranks)

    def test_empty_breakpoints_is_zero(self):
        assert percentile_from_breakpoints(42, []) == 0.0

    def test_single_breakpoint(self):
        assert percentile_from_breakpoints(42, [10]) == 1.0
        assert percentile_from_breakpoints(5, [10]) == 0.0

    def test_flat_bucket_does_not_divide_by_zero(self):
        assert 0.0 <= percentile_from_breakpoints(0, [0, 0, 0, 1]) <= 1.0


class TestCompress:
    def test_heavy_tailed_metrics_are_logged(self):
        assert compress("stars_total", 999) == pytest.approx(math.log1p(999))

    def test_other_metrics_pass_through(self):
        assert compress("active_weeks", 30) == 30.0

    def test_compression_is_monotonic(self):
        assert compress("followers", 10) < compress("followers", 100) < compress("followers", 1000)

    def test_negative_values_are_floored(self):
        assert compress("stars_total", -5) == 0.0

    def test_every_heavy_tailed_name_is_a_string(self):
        assert all(isinstance(name, str) for name in HEAVY_TAILED)


class TestBlend:
    def test_weighted_mean(self):
        assert blend([(1.0, 1.0), (0.0, 1.0)]) == pytest.approx(0.5)

    def test_respects_weights(self):
        assert blend([(1.0, 3.0), (0.0, 1.0)]) == pytest.approx(0.75)

    def test_zero_weight_returns_zero(self):
        assert blend([(1.0, 0.0)]) == 0.0

    def test_empty_returns_zero(self):
        assert blend([]) == 0.0


class TestToScore:
    def test_bounds(self):
        assert to_score(0.0) == SCORE_MIN
        assert to_score(1.0) == SCORE_MAX

    def test_clamps_out_of_range_input(self):
        assert to_score(-1.0) == SCORE_MIN
        assert to_score(2.0) == SCORE_MAX

    def test_never_exceeds_ninety_nine(self):
        assert all(SCORE_MIN <= to_score(i / 100) <= SCORE_MAX for i in range(0, 101))

    def test_is_monotonic(self):
        scores = [to_score(i / 50) for i in range(51)]
        assert scores == sorted(scores)


class TestHelpers:
    def test_clamp_score(self):
        assert clamp_score(-4) == 0
        assert clamp_score(140) == 99
        assert clamp_score(61.6) == 62

    @pytest.mark.parametrize(
        ("value", "expected"),
        [(42, "42"), (1234, "1.2k"), (1000, "1k"), (2_500_000, "2.5M"), (0, "0"), (1.5, "1.5")],
    )
    def test_human_number(self, value, expected):
        assert human_number(value) == expected
