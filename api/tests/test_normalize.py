"""The metric normaliser, including every anti-gaming rule."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from app.github.normalize import (
    MAX_CONTRIBUTIONS_PER_DAY,
    MIN_REPO_DISK_USAGE_KB,
    _calendar_days,
    _event_metrics,
    _gini,
    _player_number,
    _pr_metrics,
    _repo_metrics,
    _streaks,
    normalize_profile,
)
from tests.factories import github_bundle


def calendar(counts: list[int], start: date | None = None) -> dict:
    start = start or date(2026, 1, 5)
    weeks: list[dict] = []
    for index in range(0, len(counts), 7):
        chunk = counts[index : index + 7]
        first = start + timedelta(days=index)
        weeks.append(
            {
                "firstDay": first.isoformat(),
                "contributionDays": [
                    {
                        "date": (first + timedelta(days=offset)).isoformat(),
                        "weekday": offset,
                        "contributionCount": value,
                    }
                    for offset, value in enumerate(chunk)
                ],
            }
        )
    return {"totalContributions": sum(counts), "weeks": weeks}


class TestGini:
    def test_even_distribution_is_zero(self):
        assert _gini([10.0] * 10) == pytest.approx(0.0, abs=1e-9)

    def test_single_spike_approaches_one(self):
        assert _gini([0.0] * 99 + [100.0]) > 0.95

    def test_empty_and_all_zero_are_zero(self):
        assert _gini([]) == 0.0
        assert _gini([0.0, 0.0]) == 0.0

    def test_is_bounded(self):
        assert 0.0 <= _gini([1.0, 50.0, 3.0, 900.0]) <= 1.0


class TestStreaks:
    def test_counts_longest_run(self):
        days = _calendar_days(calendar([1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 0, 0, 0]))
        longest, _ = _streaks(days)
        assert longest == 4

    def test_current_streak_is_the_trailing_run(self):
        days = _calendar_days(calendar([1, 1, 0, 0, 1, 1, 1]))
        _, current = _streaks(days)
        assert current == 3

    def test_no_activity_is_zero(self):
        days = _calendar_days(calendar([0] * 14))
        assert _streaks(days) == (0, 0)

    def test_unbroken_year(self):
        days = _calendar_days(calendar([1] * 364))
        assert _streaks(days) == (364, 364)


class TestCalendarParsing:
    def test_days_come_back_sorted(self):
        days = _calendar_days(calendar([1] * 21))
        assert [d for d, _ in days] == sorted(d for d, _ in days)

    def test_malformed_dates_are_skipped(self):
        broken = {
            "weeks": [
                {
                    "contributionDays": [
                        {"date": "not-a-date", "contributionCount": 5},
                        {"date": None, "contributionCount": 5},
                        {"date": "2026-02-02", "contributionCount": 3},
                    ]
                }
            ]
        }
        assert _calendar_days(broken) == [(date(2026, 2, 2), 3)]

    def test_missing_calendar_is_empty(self):
        assert _calendar_days({}) == []


class TestPerDayCap:
    def test_a_scripted_day_is_capped(self):
        bundle = {
            "core": {
                "login": "spammer",
                "contributionsCollection": {
                    "contributionCalendar": calendar([500] + [0] * 363),
                },
            }
        }
        metrics = normalize_profile(bundle)
        assert metrics["contributions_total"] == 500
        assert metrics["contributions_capped"] == MAX_CONTRIBUTIONS_PER_DAY
        assert metrics["flags"]["capped_days"] == 1
        assert metrics["flags"]["contributions_discarded_by_cap"] == 500 - MAX_CONTRIBUTIONS_PER_DAY

    def test_normal_activity_is_untouched(self):
        bundle = {
            "core": {
                "login": "steady",
                "contributionsCollection": {"contributionCalendar": calendar([4] * 364)},
            }
        }
        metrics = normalize_profile(bundle)
        assert metrics["contributions_capped"] == metrics["contributions_total"]
        assert metrics["flags"]["capped_days"] == 0


class TestBurstDetection:
    def test_a_burst_then_silence_is_flagged(self):
        counts = [15] * 21 + [0] * 343  # three busy weeks, then nothing
        bundle = {
            "core": {
                "login": "burster",
                "contributionsCollection": {"contributionCalendar": calendar(counts)},
            }
        }
        metrics = normalize_profile(bundle)
        assert metrics["burst_ratio"] > 0.6
        assert metrics["flags"]["burst_pattern"] is True

    def test_sustained_work_is_not_flagged(self):
        bundle = {
            "core": {
                "login": "steady",
                "contributionsCollection": {"contributionCalendar": calendar([3] * 364)},
            }
        }
        metrics = normalize_profile(bundle)
        assert metrics["burst_ratio"] < 0.2
        assert metrics["flags"]["burst_pattern"] is False

    def test_a_long_busy_year_is_not_a_burst(self):
        """High volume concentrated in a few weeks is a burst; high volume all
        year is not, even though both have a high peak."""
        counts = [10] * 364
        bundle = {
            "core": {
                "login": "machine",
                "contributionsCollection": {"contributionCalendar": calendar(counts)},
            }
        }
        assert normalize_profile(bundle)["flags"]["burst_pattern"] is False


class TestRepoMetrics:
    def test_empty_repositories_are_not_counted_as_substantial(self):
        repos = [
            {"stargazerCount": 0, "diskUsage": 1, "languages": {"edges": []}},
            {
                "stargazerCount": 0,
                "diskUsage": MIN_REPO_DISK_USAGE_KB + 1,
                "languages": {"edges": []},
            },
            # Starred but tiny: still substantial, because somebody valued it.
            {"stargazerCount": 40, "diskUsage": 2, "languages": {"edges": []}},
        ]
        stats = _repo_metrics(repos)
        assert stats["repo_count"] == 3
        assert stats["repos_substantial"] == 2

    def test_language_breadth_ignores_trace_languages(self):
        repos = [
            {
                "stargazerCount": 5,
                "diskUsage": 500,
                "languages": {
                    "edges": [
                        {"size": 97_000, "node": {"name": "Python"}},
                        {"size": 2_900, "node": {"name": "Go"}},
                        {
                            "size": 100,
                            "node": {"name": "Makefile"},
                        },  # 0.1%: not a language you write
                    ]
                },
            }
        ]
        stats = _repo_metrics(repos)
        assert stats["language_count"] == 1
        assert stats["languages_significant"] == ["Python"]
        assert stats["top_language"] == "Python"

    def test_aggregates_stars_and_forks(self):
        repos = [
            {"stargazerCount": 10, "forkCount": 2, "diskUsage": 100, "languages": {"edges": []}},
            {"stargazerCount": 90, "forkCount": 8, "diskUsage": 900, "languages": {"edges": []}},
        ]
        stats = _repo_metrics(repos)
        assert stats["stars_total"] == 100
        assert stats["stars_max"] == 90
        assert stats["forks_total"] == 10

    def test_handles_missing_fields(self):
        stats = _repo_metrics([{}])
        assert stats["stars_total"] == 0
        assert stats["top_language"] is None

    def test_empty_list(self):
        stats = _repo_metrics([])
        assert stats["repo_count"] == 0
        assert stats["stars_max"] == 0


class TestPullRequestMetrics:
    def _pr(self, *, merged: bool, owner: str, stars: int = 10, size: int = 100, state="MERGED"):
        return {
            "merged": merged,
            "mergedAt": "2026-01-01T00:00:00Z" if merged else None,
            "state": state,
            "additions": size,
            "deletions": 0,
            "baseRepository": {"owner": {"login": owner}, "stargazerCount": stars},
        }

    def test_separates_own_repos_from_other_peoples(self):
        prs = [
            self._pr(merged=True, owner="me"),
            self._pr(merged=True, owner="someone"),
            self._pr(merged=True, owner="someone"),
        ]
        stats = _pr_metrics(prs, "me", 3)
        assert stats["prs_merged"] == 3
        assert stats["prs_merged_external"] == 2
        assert stats["pr_external_ratio"] == pytest.approx(2 / 3, abs=1e-4)

    def test_owner_match_is_case_insensitive(self):
        stats = _pr_metrics([self._pr(merged=True, owner="ME")], "me", 1)
        assert stats["prs_merged_external"] == 0

    def test_popular_repo_threshold(self):
        prs = [
            self._pr(merged=True, owner="someone", stars=499),
            self._pr(merged=True, owner="someone", stars=500),
        ]
        assert _pr_metrics(prs, "me", 2)["prs_merged_popular"] == 1

    def test_merge_rate_ignores_open_pull_requests(self):
        prs = [
            self._pr(merged=True, owner="x"),
            self._pr(merged=False, owner="x", state="CLOSED"),
            self._pr(merged=False, owner="x", state="OPEN"),
        ]
        stats = _pr_metrics(prs, "me", 3)
        assert stats["pr_merge_rate"] == pytest.approx(0.5)
        assert stats["prs_open"] == 1

    def test_size_balance_peaks_at_a_reviewable_size(self):
        small = _pr_metrics([self._pr(merged=True, owner="x", size=1)], "me", 1)
        ideal = _pr_metrics([self._pr(merged=True, owner="x", size=250)], "me", 1)
        huge = _pr_metrics([self._pr(merged=True, owner="x", size=50_000)], "me", 1)
        assert ideal["pr_size_balance"] > small["pr_size_balance"]
        assert ideal["pr_size_balance"] > huge["pr_size_balance"]

    def test_estimates_lifetime_merges_from_the_sample(self):
        prs = [self._pr(merged=True, owner="x") for _ in range(50)]
        prs += [self._pr(merged=False, owner="x", state="CLOSED") for _ in range(50)]
        stats = _pr_metrics(prs, "me", 400)  # 100 sampled of 400 total
        assert stats["prs_merged_estimated"] == 200

    def test_no_pull_requests(self):
        stats = _pr_metrics([], "me", 0)
        assert stats["pr_merge_rate"] == 0.0
        assert stats["pr_size_balance"] == 0.0
        assert stats["prs_merged_estimated"] == 0


class TestEventMetrics:
    def test_late_night_ratio(self):
        events = [{"created_at": f"2026-01-0{d}T23:30:00Z"} for d in range(1, 8)]
        events += [{"created_at": f"2026-02-0{d}T13:30:00Z"} for d in range(1, 4)]
        stats = _event_metrics(events)
        assert stats["late_night_ratio"] == pytest.approx(0.7)
        assert stats["events_sampled"] == 10

    def test_peak_hour(self):
        stats = _event_metrics([{"created_at": "2026-01-01T09:00:00Z"}] * 5)
        assert stats["peak_hour"] == 9
        assert stats["hour_histogram"][9] == 5

    def test_weekend_ratio(self):
        # 2026-01-03 is a Saturday, 2026-01-05 a Monday.
        events = [{"created_at": "2026-01-03T10:00:00Z"}, {"created_at": "2026-01-05T10:00:00Z"}]
        assert _event_metrics(events)["weekend_ratio"] == pytest.approx(0.5)

    def test_malformed_events_are_skipped(self):
        stats = _event_metrics([{"created_at": "nonsense"}, {}, {"created_at": None}])
        assert stats["events_sampled"] == 0
        assert stats["peak_hour"] is None

    def test_no_events(self):
        stats = _event_metrics([])
        assert stats["late_night_ratio"] == 0.0


class TestPlayerNumber:
    def test_is_in_range(self):
        assert all(1 <= _player_number(f"user{i}") <= 99 for i in range(300))

    def test_is_stable_and_case_insensitive(self):
        assert _player_number("torvalds") == _player_number("Torvalds")
        assert _player_number("torvalds") == _player_number("torvalds")

    def test_differs_between_logins(self):
        assert len({_player_number(f"u{i}") for i in range(60)}) > 30


class TestNormalizeProfile:
    def test_full_bundle(self):
        metrics = normalize_profile(github_bundle())
        assert metrics["login"] == "octocat"
        assert metrics["followers"] == 420
        assert metrics["country"] == "US"
        assert metrics["organization"] == "github"
        assert metrics["top_language"] == "Python"
        assert metrics["language_count"] == 3
        # 52 calendar weeks of activity can straddle 53 ISO weeks.
        assert metrics["active_weeks"] >= 52
        assert metrics["foreign_issues_on_own_repos"] == 29
        assert metrics["sponsors"] == 2
        assert 1 <= metrics["player_number"] <= 99

    def test_empty_profile_produces_a_full_metric_set(self):
        metrics = normalize_profile({"core": {"login": "ghost"}})
        assert metrics["contributions_total"] == 0
        assert metrics["flags"]["no_public_activity"] is True
        assert metrics["active_weeks"] == 0

    def test_missing_core_does_not_raise(self):
        metrics = normalize_profile({})
        assert metrics["login"] == ""

    def test_private_contributions_are_reported_separately(self):
        metrics = normalize_profile(github_bundle())
        assert metrics["contributions_private"] == 15

    def test_company_is_preferred_over_org_membership(self):
        bundle = github_bundle()
        bundle["core"]["company"] = "@acme"
        assert normalize_profile(bundle)["organization"] == "acme"

    def test_falls_back_to_organization_membership(self):
        bundle = github_bundle()
        bundle["core"]["company"] = None
        assert normalize_profile(bundle)["organization"] == "github"

    def test_external_commit_repositories_are_counted(self):
        metrics = normalize_profile(github_bundle())
        assert metrics["commit_repos_count"] == 2
        assert metrics["commit_repos_external"] == 1

    def test_account_age_is_derived(self):
        metrics = normalize_profile(github_bundle())
        assert metrics["account_age_years"] == pytest.approx(10.0, abs=0.2)

    def test_recent_account_is_flagged_as_thin(self):
        bundle = github_bundle()
        bundle["core"]["createdAt"] = (datetime.now(UTC) - timedelta(days=30)).isoformat()
        assert normalize_profile(bundle)["flags"]["thin_history"] is True
