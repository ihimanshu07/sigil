"""The engine that assembles a card from the six modules."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.core.config import settings
from app.scoring.base import SCORE_MAX, SCORE_MIN
from app.scoring.engine import ScoreCard, _rating_from, score_profile
from app.scoring.registry import ENGINE_VERSION, STAT_CODES
from app.scoring.tiers import tier_for
from tests.factories import empty_metrics, github_bundle, metrics_at_percentile


class TestRatingFrom:
    def test_equal_stats_give_that_rating(self):
        stats = dict.fromkeys(STAT_CODES, 70)
        assert _rating_from(stats, settings.normalised_stat_weights) == 70

    def test_respects_configured_weights(self):
        stats = {"DRV": 90, "GUN": 0, "STL": 0, "HST": 0, "RPT": 0, "CHA": 0}
        weights = {"DRV": 1.0, "GUN": 0.0, "STL": 0.0, "HST": 0.0, "RPT": 0.0, "CHA": 0.0}
        assert _rating_from(stats, weights) == 90

    def test_falls_back_to_a_plain_mean_when_weights_are_absent(self):
        stats = {"DRV": 60, "GUN": 80}
        assert _rating_from(stats, {}) == 70

    def test_empty_stats(self):
        assert _rating_from({}, settings.normalised_stat_weights) == SCORE_MIN

    def test_is_bounded(self):
        stats = dict.fromkeys(STAT_CODES, 99)
        assert _rating_from(stats, settings.normalised_stat_weights) == SCORE_MAX


class TestScoreProfile:
    def test_produces_all_six_stats(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        assert set(card.stats) == set(STAT_CODES)

    def test_rating_is_consistent_with_its_stats(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        assert card.rating == _rating_from(card.stats, card.weights)

    def test_tier_matches_the_rating(self, reference):
        for percentile in (0.0, 0.3, 0.6, 0.85, 1.0):
            card = score_profile(metrics_at_percentile(percentile), reference)
            expected = tier_for(card.rating)
            assert card.tier == expected.name
            assert card.tier_stars == expected.stars

    def test_rating_rises_with_percentile(self, reference):
        ratings = [
            score_profile(metrics_at_percentile(p / 10), reference).rating for p in range(11)
        ]
        assert ratings == sorted(ratings)
        assert ratings[0] == 0
        assert ratings[-1] == 99

    def test_empty_profile_is_a_rookie_not_a_crash(self, reference):
        card = score_profile(empty_metrics(), reference)
        assert card.rating == 0
        assert card.tier == "Rookie"
        assert card.tier_stars == 1
        assert card.archetype

    def test_every_profile_gets_an_archetype(self, reference):
        for percentile in (0.0, 0.2, 0.5, 0.8, 1.0):
            card = score_profile(metrics_at_percentile(percentile), reference)
            assert card.archetype and card.archetype_slug and card.archetype_blurb

    def test_records_the_engine_version(self, reference):
        assert score_profile(metrics_at_percentile(0.5), reference).engine_version == ENGINE_VERSION

    def test_uses_the_reference_prior_when_no_distribution_is_given(self):
        card = score_profile(metrics_at_percentile(0.5))
        assert card.population_source == "bootstrap-prior"

    def test_accepts_an_explicit_timestamp(self, reference):
        when = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
        assert (
            score_profile(metrics_at_percentile(0.5), reference, computed_at=when).computed_at
            == when
        )


class TestTransparency:
    """Full disclosure of the score is a product requirement, not a nicety."""

    def test_every_stat_carries_its_working(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        for code in STAT_CODES:
            detail = card.stat_details[code]
            assert detail["score"] == card.stats[code]
            assert detail["sub_metrics"]
            assert detail["explanation"]

    def test_sub_metrics_expose_raw_value_and_percentile(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        for detail in card.stat_details.values():
            for sub in detail["sub_metrics"]:
                assert "raw" in sub
                assert 0.0 <= sub["percentile"] <= 1.0
                assert sub["percentile_display"].startswith(("top ", "bottom "))

    def test_percentiles_are_reported_per_stat_and_overall(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        assert set(card.percentiles) == set(STAT_CODES) | {"OVERALL"}
        assert all(0.0 <= v <= 1.0 for v in card.percentiles.values())

    def test_weights_are_published_and_normalised(self, reference):
        card = score_profile(metrics_at_percentile(0.5), reference)
        assert set(card.weights) == set(STAT_CODES)
        assert sum(card.weights.values()) == pytest.approx(1.0)

    def test_penalties_are_itemised_with_reasons(self, reference):
        metrics = {**metrics_at_percentile(0.7), "flags": {"burst_pattern": True}}
        card = score_profile(metrics, reference)
        assert card.penalties["DRV"]["points"] > 0
        assert card.penalties["DRV"]["reasons"]

    def test_anti_gaming_flags_are_carried_through(self, reference):
        metrics = {**metrics_at_percentile(0.5), "flags": {"capped_days": 3}}
        assert score_profile(metrics, reference).penalties["flags"]["capped_days"] == 3

    def test_next_tier_target_is_reported(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        assert card.points_to_next_tier is not None
        assert card.next_tier_name

    def test_top_tier_has_no_next_target(self, reference):
        card = score_profile(metrics_at_percentile(1.0), reference)
        assert card.points_to_next_tier is None
        assert card.next_tier_name is None

    def test_languages_are_summarised(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        assert card.languages["top"] == "Python"
        assert card.languages["share"]
        assert card.languages["count"] >= 1


class TestStoredMetrics:
    def test_bulky_fields_are_not_persisted(self, reference):
        metrics = {
            **metrics_at_percentile(0.5),
            "language_bytes": {"Python": 1},
            "hour_histogram": [0] * 24,
            "weekly_totals": [1] * 52,
            "avatar_url": "https://example.test/a.png",
        }
        stored = score_profile(metrics, reference).raw_metrics
        for dropped in ("language_bytes", "hour_histogram", "weekly_totals", "avatar_url"):
            assert dropped not in stored

    def test_scoring_inputs_are_retained(self, reference):
        stored = score_profile(metrics_at_percentile(0.5), reference).raw_metrics
        for kept in ("stars_total", "followers", "active_weeks", "prs_merged_external"):
            assert kept in stored


class TestSerialisation:
    def test_card_round_trips_to_a_dict(self, reference):
        card = score_profile(metrics_at_percentile(0.6), reference)
        payload = card.as_dict()
        assert payload["rating"] == card.rating
        assert payload["stats"] == card.stats
        assert isinstance(payload["computed_at"], str)

    def test_is_json_serialisable(self, reference):
        import json

        payload = score_profile(metrics_at_percentile(0.6), reference).as_dict()
        assert json.loads(json.dumps(payload))["login"] == "probe"


class TestEndToEnd:
    def test_raw_github_payload_becomes_a_card(self, reference):
        from app.github.normalize import normalize_profile

        card = score_profile(normalize_profile(github_bundle()), reference)
        assert isinstance(card, ScoreCard)
        assert card.login == "octocat"
        assert 0 < card.rating < 100
        assert card.tier_stars in (1, 2, 3, 4, 5)
        assert card.languages["top"] == "Python"

    def test_an_account_with_nothing_on_it_still_renders(self, reference):
        from app.github.normalize import normalize_profile

        card = score_profile(normalize_profile({"core": {"login": "ghost"}}), reference)
        assert card.rating == 0
        assert card.archetype
        assert card.stat_details["DRV"]["explanation"]
