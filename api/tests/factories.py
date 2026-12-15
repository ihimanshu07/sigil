"""Metric fixtures for scoring tests.

``metrics_at_percentile`` builds a synthetic profile sitting at a chosen
percentile of the reference distribution, which lets tests assert on
calibration ("a p90 profile should score in the eighties") rather than on
magic numbers.
"""

from __future__ import annotations

from typing import Any

from app.scoring.population import load_reference_distribution

# Metrics whose reference breakpoints are the direct inputs to a module.
_DIRECT_METRICS = [
    "contributions_capped",
    "active_weeks",
    "longest_streak",
    "current_streak",
    "active_days",
    "mean_active_day",
    "commits_12mo",
    "prs_merged_estimated",
    "prs_merged_external",
    "prs_merged_popular",
    "pr_merge_rate",
    "pr_size_balance",
    "pr_external_ratio",
    "review_contributions_12mo",
    "review_repos_count",
    "issue_contributions_12mo",
    "discussion_comments",
    "repos_substantial",
    "disk_usage_max_kb",
    "commits_in_top_repo",
    "language_count",
    "repos_contributed_to",
    "commit_repos_count",
    "stars_total",
    "stars_max",
    "forks_total",
    "followers",
    "foreign_issues_on_own_repos",
    "sponsors",
    "discussions_started",
    "account_age_years",
    "gists",
    "organizations_count",
]


def empty_metrics(login: str = "ghost") -> dict[str, Any]:
    """A profile with nothing on it: the 'brand new account' edge case."""
    return {
        "login": login,
        "flags": {"thin_history": True, "no_public_activity": True},
        "account_age_days": 10,
        "contributions_total": 0,
        "weekly_gini": 0.0,
        "active_weeks": 0,
    }


def metrics_at_percentile(percentile: float, login: str = "probe") -> dict[str, Any]:
    """Build metrics placed at ``percentile`` (0..1) of the reference prior."""
    dist = load_reference_distribution()
    index = max(0.0, min(1.0, percentile))
    metrics: dict[str, Any] = {"login": login, "flags": {}}

    for metric in _DIRECT_METRICS:
        bps = dist.breakpoints.get(metric)
        if not bps:
            continue
        position = index * (len(bps) - 1)
        lo = int(position)
        hi = min(lo + 1, len(bps) - 1)
        frac = position - lo
        metrics[metric] = bps[lo] + (bps[hi] - bps[lo]) * frac

    # Derived inputs the modules read but the distribution does not hold.
    consistency = dist.breakpoints["consistency_index"]
    pos = index * (len(consistency) - 1)
    lo, hi = int(pos), min(int(pos) + 1, len(consistency) - 1)
    value = consistency[lo] + (consistency[hi] - consistency[lo]) * (pos - lo)
    metrics["weekly_gini"] = round(1.0 - value, 4)

    metrics.update(
        {
            "repo_count": int(metrics.get("repos_substantial", 0)) + 2,
            "prs_total": int(metrics.get("prs_merged_estimated", 0)) + 2,
            "prs_sampled": min(100, int(metrics.get("prs_merged_estimated", 0)) + 2),
            "pr_median_size": 250,
            "following": 80,
            "account_age_days": int(float(metrics.get("account_age_years", 1)) * 365),
            "contributions_total": int(metrics.get("contributions_capped", 0)),
            "contributions_private": 0,
            "late_night_ratio": 0.1,
            "weekend_ratio": 0.2,
            "events_sampled": 100,
            "top_language": "Python",
            "language_share": {"Python": 70.0, "Go": 20.0, "Shell": 10.0},
            "languages_significant": ["Python", "Go", "Shell"],
        }
    )
    if metrics["account_age_days"] >= 180:
        metrics["flags"]["thin_history"] = False
    else:
        metrics["flags"]["thin_history"] = True
    return metrics


def github_bundle(
    login: str = "octocat",
    *,
    typename: str = "User",
    contributions_per_day: int = 3,
    stars: int = 120,
    merged_prs: int = 12,
) -> dict[str, Any]:
    """A minimal but structurally complete ``fetch_profile_bundle`` payload."""
    from datetime import UTC, date, datetime, timedelta

    today = date.today()
    weeks = []
    for w in range(52):
        first = today - timedelta(days=(51 - w) * 7)
        weeks.append(
            {
                "firstDay": first.isoformat(),
                "contributionDays": [
                    {
                        "date": (first + timedelta(days=d)).isoformat(),
                        "weekday": d,
                        "contributionCount": contributions_per_day,
                    }
                    for d in range(7)
                ],
            }
        )

    return {
        "core": {
            "__typename": typename,
            "databaseId": 583231,
            "login": login,
            "name": "The Octocat",
            "bio": "Builder of things",
            "avatarUrl": "https://avatars.githubusercontent.com/u/583231",
            "company": "@github",
            "location": "San Francisco, CA",
            "websiteUrl": "https://github.blog",
            "twitterUsername": None,
            "createdAt": (datetime.now(UTC) - timedelta(days=3650)).isoformat(),
            "isHireable": False,
            "followers": {"totalCount": 420},
            "following": {"totalCount": 9},
            "gists": {"totalCount": 8},
            "organizations": {"nodes": [{"login": "github", "name": "GitHub"}]},
            "repositories": {"totalCount": 8},
            "repositoriesContributedTo": {"totalCount": 14},
            "contributionsCollection": {
                "totalCommitContributions": contributions_per_day * 364,
                "totalPullRequestContributions": merged_prs + 3,
                "totalPullRequestReviewContributions": 37,
                "totalIssueContributions": 21,
                "totalRepositoryContributions": 4,
                "restrictedContributionsCount": 15,
                "hasAnyContributions": True,
                "contributionCalendar": {
                    "totalContributions": contributions_per_day * 364,
                    "weeks": weeks,
                },
                "commitContributionsByRepository": [
                    {
                        "contributions": {"totalCount": 120},
                        "repository": {
                            "nameWithOwner": f"{login}/alpha",
                            "isPrivate": False,
                            "isFork": False,
                            "primaryLanguage": {"name": "Python"},
                            "owner": {"login": login},
                        },
                    },
                    {
                        "contributions": {"totalCount": 40},
                        "repository": {
                            "nameWithOwner": "someone/beta",
                            "isPrivate": False,
                            "isFork": False,
                            "primaryLanguage": {"name": "Go"},
                            "owner": {"login": "someone"},
                        },
                    },
                ],
                "pullRequestReviewContributionsByRepository": [
                    {
                        "contributions": {"totalCount": 20},
                        "repository": {
                            "nameWithOwner": "someone/beta",
                            "owner": {"login": "someone"},
                        },
                    }
                ],
            },
            "topRepositories": {
                "totalCount": 8,
                "nodes": [
                    {
                        "name": "alpha",
                        "nameWithOwner": f"{login}/alpha",
                        "description": "Main project",
                        "isArchived": False,
                        "isTemplate": False,
                        "stargazerCount": stars,
                        "forkCount": 18,
                        "diskUsage": 9000,
                        "createdAt": (datetime.now(UTC) - timedelta(days=900)).isoformat(),
                        "pushedAt": (datetime.now(UTC) - timedelta(days=4)).isoformat(),
                        "primaryLanguage": {"name": "Python", "color": "#3572A5"},
                        "languages": {
                            "totalSize": 100000,
                            "edges": [
                                {"size": 70000, "node": {"name": "Python", "color": "#3572A5"}},
                                {"size": 25000, "node": {"name": "Go", "color": "#00ADD8"}},
                                {"size": 5000, "node": {"name": "Shell", "color": "#89e051"}},
                            ],
                        },
                        "watchers": {"totalCount": 20},
                        "issues": {"totalCount": 5},
                        "defaultBranchRef": {"target": {"history": {"totalCount": 640}}},
                    },
                    {
                        "name": "scratch",
                        "nameWithOwner": f"{login}/scratch",
                        "description": None,
                        "isArchived": False,
                        "isTemplate": False,
                        "stargazerCount": 0,
                        "forkCount": 0,
                        "diskUsage": 1,
                        "createdAt": (datetime.now(UTC) - timedelta(days=100)).isoformat(),
                        "pushedAt": (datetime.now(UTC) - timedelta(days=99)).isoformat(),
                        "primaryLanguage": None,
                        "languages": {"totalSize": 0, "edges": []},
                        "watchers": {"totalCount": 0},
                        "issues": {"totalCount": 0},
                        "defaultBranchRef": None,
                    },
                ],
            },
            "pullRequests": {
                "totalCount": merged_prs + 3,
                "nodes": [
                    {
                        "createdAt": (datetime.now(UTC) - timedelta(days=30 + i)).isoformat(),
                        "mergedAt": (
                            (datetime.now(UTC) - timedelta(days=28 + i)).isoformat()
                            if i < merged_prs
                            else None
                        ),
                        "closedAt": None,
                        "state": "MERGED" if i < merged_prs else "OPEN",
                        "additions": 120,
                        "deletions": 40,
                        "changedFiles": 6,
                        "title": f"Fix thing {i}",
                        "merged": i < merged_prs,
                        "baseRepository": {
                            "nameWithOwner": "someone/beta" if i % 2 else f"{login}/alpha",
                            "isFork": False,
                            "stargazerCount": 1200 if i % 2 else stars,
                            "owner": {"login": "someone" if i % 2 else login},
                        },
                    }
                    for i in range(merged_prs + 3)
                ],
            },
            "issues": {"totalCount": 34},
        },
        "extras": {
            "sponsors": {"totalCount": 2},
            "sponsoring": {"totalCount": 1},
            "repositoryDiscussions": {"totalCount": 3},
            "repositoryDiscussionComments": {"totalCount": 14},
            "starredRepositories": {"totalCount": 310},
        },
        "foreign_issues": 29,
        "events": [
            {
                "type": "PushEvent",
                "created_at": (datetime.now(UTC) - timedelta(hours=i * 7))
                .isoformat()
                .replace("+00:00", "Z"),
            }
            for i in range(60)
        ],
        "fetched_at": datetime.now(UTC).isoformat(),
        "window_days": 365,
    }
