"""Archetype rules."""

from __future__ import annotations

from app.scoring.archetypes import ARCHETYPES, archetype_for

BALANCED = {"DRV": 55, "GUN": 55, "STL": 55, "HST": 55, "RPT": 55, "CHA": 55}


def stats(**overrides: int) -> dict[str, int]:
    merged = dict(BALANCED)
    merged.update(overrides)
    return merged


class TestCatalogue:
    def test_slugs_are_unique(self):
        slugs = [a.slug for a in ARCHETYPES]
        assert len(slugs) == len(set(slugs))

    def test_titles_are_unique(self):
        titles = [a.title for a in ARCHETYPES]
        assert len(titles) == len(set(titles))

    def test_every_archetype_has_a_blurb(self):
        assert all(a.blurb.strip() for a in ARCHETYPES)

    def test_contains_no_trademarked_terms(self):
        """The brief forbids any game or studio name appearing in the product."""
        banned = {"gta", "rockstar", "vice city", "wasted", "grand theft"}
        for archetype in ARCHETYPES:
            text = f"{archetype.title} {archetype.blurb} {archetype.slug}".lower()
            assert not any(word in text for word in banned)


class TestMatching:
    def test_always_returns_something(self):
        assert archetype_for({}, {}).slug
        assert archetype_for(stats(), {"account_age_days": 4000, "contributions_total": 900})

    def test_night_coder_needs_both_ratio_and_sample_size(self):
        hot = {"late_night_ratio": 0.5, "events_sampled": 100}
        assert archetype_for(stats(), hot).slug == "night-coder"
        # Same ratio on a tiny sample is noise, not a pattern.
        thin = {
            "late_night_ratio": 0.5,
            "events_sampled": 3,
            "account_age_days": 4000,
            "contributions_total": 900,
        }
        assert archetype_for(stats(), thin).slug != "night-coder"

    def test_streak_keeper(self):
        assert archetype_for(stats(), {"longest_streak": 150}).slug == "streak-keeper"
        assert (
            archetype_for(
                stats(),
                {"longest_streak": 99, "account_age_days": 4000, "contributions_total": 900},
            ).slug
            != "streak-keeper"
        )

    def test_review_paladin_requires_stl_to_lead(self):
        assert archetype_for(stats(STL=85), {}).slug == "review-paladin"
        assert archetype_for(stats(STL=55, GUN=85), {}).slug != "review-paladin"

    def test_merge_master(self):
        result = archetype_for(
            stats(GUN=80),
            {"pr_merge_rate": 0.9, "prs_merged_external": 40, "language_count": 2},
        )
        assert result.slug == "merge-master"

    def test_bug_slayer_reads_small_merged_changes(self):
        result = archetype_for(
            stats(GUN=60),
            {
                "prs_merged_estimated": 40,
                "pr_median_size": 12,
                "language_count": 1,
                "pr_merge_rate": 0.5,
            },
        )
        assert result.slug == "bug-slayer"

    def test_polyglot(self):
        assert archetype_for(stats(), {"language_count": 7}).slug == "polyglot"

    def test_all_rounder_needs_a_tight_spread(self):
        assert (
            archetype_for(stats(), {"account_age_days": 4000, "contributions_total": 900}).slug
            == "all-rounder"
        )

    def test_specialist_needs_a_wide_spread(self):
        result = archetype_for(
            {"DRV": 20, "GUN": 20, "STL": 20, "HST": 20, "RPT": 20, "CHA": 70},
            {"account_age_days": 4000, "contributions_total": 900},
        )
        assert result.slug in {"specialist", "crowd-favourite", "community-builder"}

    def test_fresh_recruit_for_a_new_account(self):
        result = archetype_for(
            {"DRV": 10, "GUN": 0, "STL": 0, "HST": 5, "RPT": 0, "CHA": 0},
            {"account_age_days": 30, "contributions_total": 4},
        )
        assert result.slug == "rookie-driver"

    def test_a_raising_rule_does_not_break_scoring(self):
        """Archetype rules must be fail-safe: a rule that throws is skipped."""

        class Exploding(dict):
            def get(self, *args, **kwargs):
                raise RuntimeError("boom")

        assert archetype_for(stats(), Exploding()).slug  # falls through to the default
