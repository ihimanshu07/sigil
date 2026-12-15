"""Every stat module, individually.

The shared contract is checked for all six by parametrisation; each module then
has its own class for the behaviour that is specific to it, above all its
anti-gaming rules.
"""

from __future__ import annotations

import pytest

from app.scoring.base import SCORE_MAX, SCORE_MIN, StatResult, SubMetric
from app.scoring.modules import cha, drv, gun, hst, rpt, stl
from app.scoring.registry import STAT_CODES, STAT_MODULES
from tests.factories import empty_metrics, metrics_at_percentile

MODULES = [drv, gun, stl, hst, rpt, cha]
MODULE_IDS = [m.CODE for m in MODULES]


@pytest.fixture
def mid():
    return metrics_at_percentile(0.5)


# ---------------------------------------------------------------------------
# The contract every module must satisfy
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("module", MODULES, ids=MODULE_IDS)
class TestModuleContract:
    def test_declares_its_identity(self, module):
        assert module.CODE in STAT_CODES
        assert module.NAME and module.TAGLINE and module.DESCRIPTION
        assert len(module.MEASURES) >= 3

    def test_weights_are_positive(self, module):
        assert module.WEIGHTS
        assert all(w > 0 for w in module.WEIGHTS.values())

    def test_weights_sum_to_one(self, module):
        assert sum(module.WEIGHTS.values()) == pytest.approx(1.0, abs=0.01)

    def test_returns_a_stat_result(self, module, reference, mid):
        result = module.compute(mid, reference)
        assert isinstance(result, StatResult)
        assert result.code == module.CODE

    def test_score_is_within_bounds(self, module, reference):
        for percentile in (0.0, 0.25, 0.5, 0.75, 1.0):
            score = module.compute(metrics_at_percentile(percentile), reference).score
            assert SCORE_MIN <= score <= SCORE_MAX

    def test_empty_profile_scores_zero(self, module, reference):
        assert module.compute(empty_metrics(), reference).score == 0

    def test_perfect_profile_scores_ninety_nine(self, module, reference):
        assert module.compute(metrics_at_percentile(1.0), reference).score == SCORE_MAX

    def test_score_increases_with_percentile(self, module, reference):
        scores = [module.compute(metrics_at_percentile(p / 10), reference).score for p in range(11)]
        assert scores == sorted(scores), f"{module.CODE} is not monotonic: {scores}"

    def test_emits_one_sub_metric_per_weight(self, module, reference, mid):
        result = module.compute(mid, reference)
        assert {s.key for s in result.sub_metrics} == set(module.WEIGHTS)

    def test_sub_metrics_are_fully_described(self, module, reference, mid):
        for sub in module.compute(mid, reference).sub_metrics:
            assert isinstance(sub, SubMetric)
            assert sub.label.strip()
            assert sub.display.strip()
            assert sub.description.strip()
            assert 0.0 <= sub.percentile <= 1.0
            assert sub.weight > 0

    def test_explains_itself(self, module, reference, mid):
        assert len(module.compute(mid, reference).explanation) > 20

    def test_serialises(self, module, reference, mid):
        payload = module.compute(mid, reference).as_dict()
        assert payload["code"] == module.CODE
        assert isinstance(payload["sub_metrics"], list)
        assert "penalty" in payload and "explanation" in payload

    def test_missing_metrics_do_not_raise(self, module, reference):
        assert module.compute({"login": "x", "flags": {}}, reference).score == 0

    def test_none_values_do_not_raise(self, module, reference):
        metrics = dict.fromkeys(module.WEIGHTS)
        metrics.update({"login": "x", "flags": {}})
        assert module.compute(metrics, reference).score >= 0

    def test_description_is_trademark_clean(self, module):
        banned = {"gta", "rockstar", "vice city", "wasted", "grand theft", "fifa", "ea sports"}
        text = f"{module.NAME} {module.TAGLINE} {module.DESCRIPTION}".lower()
        assert not any(word in text for word in banned)


# ---------------------------------------------------------------------------
# DRV
# ---------------------------------------------------------------------------


class TestDrive:
    def test_consistency_is_the_inverse_of_weekly_inequality(self, reference):
        base = metrics_at_percentile(0.6)
        even = {**base, "weekly_gini": 0.05}
        spiky = {**base, "weekly_gini": 0.95}
        assert drv.compute(even, reference).score > drv.compute(spiky, reference).score

    def test_an_empty_calendar_is_not_perfectly_consistent(self, reference):
        """Zero inequality over zero weeks must not read as p100 consistency."""
        metrics = {"login": "x", "flags": {}, "weekly_gini": 0.0, "active_weeks": 0}
        sub = next(
            s for s in drv.compute(metrics, reference).sub_metrics if s.key == "consistency_index"
        )
        assert sub.raw == 0.0
        assert sub.percentile == 0.0

    def test_burst_pattern_is_penalised(self, reference):
        base = metrics_at_percentile(0.7)
        clean = drv.compute({**base, "flags": {}}, reference)
        bursty = drv.compute({**base, "flags": {"burst_pattern": True}}, reference)
        assert bursty.score < clean.score
        assert bursty.penalty > 0
        assert any("concentrated" in r for r in bursty.penalty_reasons)

    def test_capped_contributions_are_disclosed(self, reference):
        metrics = {
            **metrics_at_percentile(0.5),
            "flags": {"contributions_discarded_by_cap": 400},
        }
        result = drv.compute(metrics, reference)
        assert any("20-per-day cap" in r for r in result.penalty_reasons)

    def test_private_contributions_are_noted_not_counted(self, reference):
        metrics = {**metrics_at_percentile(0.5), "contributions_private": 300}
        result = drv.compute(metrics, reference)
        assert any("private" in n for n in result.notes)

    def test_penalty_cannot_push_below_zero(self, reference):
        metrics = {**empty_metrics(), "flags": {"burst_pattern": True}}
        assert drv.compute(metrics, reference).score == 0


# ---------------------------------------------------------------------------
# GUN
# ---------------------------------------------------------------------------


class TestGunplay:
    def test_external_merges_outweigh_own_repo_merges(self, reference):
        own = {
            "login": "x",
            "flags": {},
            "prs_merged_estimated": 80,
            "prs_merged_external": 0,
            "pr_merge_rate": 0.9,
            "pr_size_balance": 0.7,
            "prs_total": 85,
            "prs_sampled": 85,
            "pr_median_size": 200,
        }
        external = {**own, "prs_merged_external": 40}
        assert gun.compute(external, reference).score > gun.compute(own, reference).score

    def test_unmerged_wall_is_penalised(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "prs_merged_estimated": 4,
            "prs_merged_external": 2,
            "prs_merged_popular": 0,
            "pr_merge_rate": 0.1,
            "pr_size_balance": 0.5,
            "prs_total": 60,
            "prs_sampled": 60,
            "pr_median_size": 100,
        }
        result = gun.compute(metrics, reference)
        assert result.penalty > 0
        assert any("one in five" in r for r in result.penalty_reasons)

    def test_typo_sized_changes_are_penalised(self, reference):
        metrics = {
            **metrics_at_percentile(0.7),
            "pr_median_size": 1,
            "prs_merged_estimated": 40,
            "prs_total": 45,
            "prs_sampled": 45,
        }
        result = gun.compute(metrics, reference)
        assert any("one or two lines" in r for r in result.penalty_reasons)

    def test_normal_sized_changes_are_not_penalised(self, reference):
        metrics = {**metrics_at_percentile(0.7), "pr_median_size": 220}
        assert not any(
            "one or two lines" in r for r in gun.compute(metrics, reference).penalty_reasons
        )

    def test_sampling_is_disclosed(self, reference):
        metrics = {**metrics_at_percentile(0.6), "prs_total": 900, "prs_sampled": 100}
        assert any("most recent" in n for n in gun.compute(metrics, reference).notes)


# ---------------------------------------------------------------------------
# STL
# ---------------------------------------------------------------------------


class TestStealth:
    def test_reviews_dominate_the_stat(self):
        assert max(stl.WEIGHTS, key=lambda k: stl.WEIGHTS[k]) == "review_contributions_12mo"

    def test_reviews_concentrated_in_one_repo_are_penalised(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "review_contributions_12mo": 400,
            "review_repos_count": 1,
            "issue_contributions_12mo": 10,
            "discussion_comments": 2,
        }
        result = stl.compute(metrics, reference)
        assert result.penalty > 0
        assert any("one repository" in r for r in result.penalty_reasons)

    def test_reviews_spread_across_repos_are_not_penalised(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "review_contributions_12mo": 400,
            "review_repos_count": 12,
            "issue_contributions_12mo": 10,
            "discussion_comments": 2,
        }
        assert stl.compute(metrics, reference).penalty == 0

    def test_inactive_reviewer_gets_a_hint(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "review_contributions_12mo": 0,
            "issue_contributions_12mo": 0,
        }
        assert any("Reviewing a pull request" in n for n in stl.compute(metrics, reference).notes)


# ---------------------------------------------------------------------------
# HST
# ---------------------------------------------------------------------------


class TestHeist:
    def test_padded_profiles_are_penalised(self, reference):
        metrics = {
            **metrics_at_percentile(0.6),
            "repo_count": 50,
            "flags": {"low_substance_repos": 40},
        }
        result = hst.compute(metrics, reference)
        assert result.penalty > 0
        assert any("empty or near-empty" in r for r in result.penalty_reasons)

    def test_a_few_empty_repos_are_disclosed_but_not_penalised(self, reference):
        metrics = {
            **metrics_at_percentile(0.6),
            "repo_count": 30,
            "flags": {"low_substance_repos": 2},
        }
        result = hst.compute(metrics, reference)
        assert result.penalty == 0
        assert any("excluded" in r for r in result.penalty_reasons)

    def test_large_projects_display_in_megabytes(self, reference):
        metrics = {**metrics_at_percentile(0.9), "disk_usage_max_kb": 200_000}
        sub = next(
            s for s in hst.compute(metrics, reference).sub_metrics if s.key == "disk_usage_max_kb"
        )
        assert sub.display.endswith("MB")

    def test_language_breadth_matters(self, reference):
        narrow = {**metrics_at_percentile(0.5), "language_count": 1}
        broad = {**metrics_at_percentile(0.5), "language_count": 10}
        assert hst.compute(broad, reference).score > hst.compute(narrow, reference).score


# ---------------------------------------------------------------------------
# RPT
# ---------------------------------------------------------------------------


class TestReputation:
    def test_is_log_scaled(self, reference):
        """Each tenfold increase should move the score by a similar amount."""

        def score(stars: int) -> int:
            return rpt.compute(
                {
                    "login": "x",
                    "flags": {},
                    "stars_total": stars,
                    "stars_max": stars,
                    "followers": 10,
                    "forks_total": 10,
                    "following": 20,
                },
                reference,
            ).score

        step_small = score(100) - score(10)
        step_large = score(10_000) - score(1_000)
        assert step_small > 0
        assert abs(step_small - step_large) < step_small * 2

    def test_follow_farming_is_penalised(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "stars_total": 2,
            "stars_max": 1,
            "followers": 900,
            "forks_total": 0,
            "following": 4000,
        }
        result = rpt.compute(metrics, reference)
        assert result.penalty > 0
        assert any("follow-back" in r for r in result.penalty_reasons)

    def test_genuine_reputation_is_not_penalised(self, reference):
        metrics = {
            "login": "x",
            "flags": {},
            "stars_total": 5000,
            "stars_max": 4000,
            "followers": 3000,
            "forks_total": 900,
            "following": 600,
        }
        assert rpt.compute(metrics, reference).penalty == 0

    def test_discloses_log_scaling(self, reference):
        notes = rpt.compute(metrics_at_percentile(0.5), reference).notes
        assert any("log-scaled" in n for n in notes)


# ---------------------------------------------------------------------------
# CHA
# ---------------------------------------------------------------------------


class TestCharisma:
    def test_foreign_issues_dominate_the_stat(self):
        assert max(cha.WEIGHTS, key=lambda k: cha.WEIGHTS[k]) == "foreign_issues_on_own_repos"

    def test_new_accounts_are_discounted(self, reference):
        base = metrics_at_percentile(0.7)
        mature = cha.compute({**base, "flags": {}}, reference)
        fresh = cha.compute({**base, "flags": {"thin_history": True}}, reference)
        assert fresh.score < mature.score
        assert any("six months" in r for r in fresh.penalty_reasons)

    def test_account_age_displays_with_one_decimal(self, reference):
        metrics = {**metrics_at_percentile(0.5), "account_age_years": 4.25}
        sub = next(
            s for s in cha.compute(metrics, reference).sub_metrics if s.key == "account_age_years"
        )
        assert sub.display == "4.2"


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


class TestRegistry:
    def test_registers_exactly_the_six_stats(self):
        assert STAT_CODES == ("DRV", "GUN", "STL", "HST", "RPT", "CHA")

    def test_order_matches_the_card_grid(self):
        assert [s.code for s in STAT_MODULES] == list(STAT_CODES)

    def test_every_entry_is_describable(self):
        for stat in STAT_MODULES:
            payload = stat.as_dict()
            assert payload["code"] and payload["name"] and payload["description"]
            assert payload["sub_metric_weights"]
            assert 0 < payload["stat_weight"] < 1

    def test_stat_weights_sum_to_one(self):
        total = sum(s.as_dict()["stat_weight"] for s in STAT_MODULES)
        assert total == pytest.approx(1.0)

    def test_registered_stats_delegate_to_their_module(self, reference):
        for stat in STAT_MODULES:
            assert stat.compute(metrics_at_percentile(0.5), reference).code == stat.code
