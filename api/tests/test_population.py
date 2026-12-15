"""Population distribution and its bootstrap prior."""

from __future__ import annotations

import pytest

from app.scoring.population import Distribution, load_reference_distribution, quantiles_from_values
from app.scoring.registry import STAT_MODULES


class TestReferenceDistribution:
    def test_loads_and_is_marked_as_a_prior(self, reference):
        assert reference.is_reference
        assert reference.population_size == 0
        assert len(reference.breakpoints) > 20

    def test_is_cached_between_calls(self):
        assert load_reference_distribution() is load_reference_distribution()

    def test_every_breakpoint_list_is_sorted(self, reference):
        for metric, bps in reference.breakpoints.items():
            assert bps == sorted(bps), f"{metric} breakpoints are not ascending"

    def test_every_breakpoint_list_has_eleven_deciles(self, reference):
        for metric, bps in reference.breakpoints.items():
            assert len(bps) == 11, f"{metric} has {len(bps)} breakpoints, expected 11"

    def test_covers_every_sub_metric_every_module_reads(self, reference):
        """A module reading a metric absent from the prior would silently score
        zero on it, so the prior must cover all of them."""
        derived = {"consistency_index"}  # computed, not measured
        for stat in STAT_MODULES:
            for key in stat.weights:
                assert key in reference.breakpoints or key in derived, (
                    f"{stat.code} reads '{key}' but the reference distribution has no "
                    "breakpoints for it"
                )


class TestPercentile:
    def test_unknown_metric_returns_zero_rather_than_raising(self, reference):
        assert reference.percentile("not_a_metric", 500) == 0.0

    def test_none_is_treated_as_zero(self, reference):
        assert reference.percentile("stars_total", None) == 0.0

    def test_non_numeric_is_treated_as_zero(self, reference):
        assert reference.percentile("stars_total", "many") == 0.0

    def test_heavy_tailed_metric_uses_log_space(self, reference):
        """With log compression the 10->100 step is worth more than
        1000->10000 would be on a linear scale."""
        low = reference.percentile("stars_total", 10)
        mid = reference.percentile("stars_total", 100)
        high = reference.percentile("stars_total", 1000)
        assert low < mid < high
        assert (mid - low) > 0

    def test_is_bounded(self, reference):
        for value in (-1, 0, 1, 10**9):
            assert 0.0 <= reference.percentile("followers", value) <= 1.0


class TestDistributionSerialisation:
    def test_round_trips(self):
        original = Distribution(
            breakpoints={"stars_total": [0, 1, 2]}, population_size=120, source="measured"
        )
        restored = Distribution.from_dict(original.as_dict())
        assert restored.breakpoints == original.breakpoints
        assert restored.population_size == 120
        assert restored.source == "measured"
        assert not restored.is_reference

    def test_from_empty_dict_is_safe(self):
        dist = Distribution.from_dict({})
        assert dist.breakpoints == {}
        assert dist.percentile("stars_total", 5) == 0.0


class TestQuantilesFromValues:
    def test_endpoints_are_min_and_max(self):
        q = quantiles_from_values([5, 1, 9, 3, 7])
        assert q[0] == 1.0
        assert q[-1] == 9.0

    def test_returns_one_more_than_buckets(self):
        assert len(quantiles_from_values(list(range(100)), buckets=10)) == 11
        assert len(quantiles_from_values(list(range(100)), buckets=4)) == 5

    def test_is_ascending(self):
        q = quantiles_from_values([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5])
        assert q == sorted(q)

    def test_empty_input(self):
        assert quantiles_from_values([]) == []

    def test_single_value(self):
        assert quantiles_from_values([7]) == [7.0] * 11

    def test_ignores_none(self):
        assert quantiles_from_values([1, None, 3])[0] == 1.0  # type: ignore[list-item]

    def test_measured_quantiles_feed_back_into_percentile(self):
        values = [float(v) for v in range(0, 1000, 10)]
        dist = Distribution(
            breakpoints={"active_weeks": quantiles_from_values(values)},
            population_size=100,
            source="measured",
        )
        assert dist.percentile("active_weeks", 0) == pytest.approx(0.0)
        assert dist.percentile("active_weeks", 990) == pytest.approx(1.0)
        assert dist.percentile("active_weeks", 500) == pytest.approx(0.5, abs=0.06)
