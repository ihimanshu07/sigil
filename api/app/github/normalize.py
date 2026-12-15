"""Turn a raw GitHub payload into the flat metric dictionary the scoring
engine consumes.

Everything anti-gaming happens here rather than in the scoring modules, so the
modules stay pure functions of clean metrics and are trivial to unit-test:

* a per-day contribution cap stops one scripted afternoon from dominating DRV;
* commits into repositories with no stars *and* no real content are discounted
  as likely filler;
* a burst ratio measures how concentrated the year's work is, which is what a
  "commit every day for a week then vanish" pattern looks like;
* forks are excluded upstream by the GraphQL query itself.
"""

from __future__ import annotations

import hashlib
import math
import statistics
from datetime import UTC, date, datetime
from typing import Any

from app.github.geo import infer_country

# No single day may contribute more than this to the volume metrics. GitHub's
# own calendar tops out around 100+; real sustained work rarely exceeds ~20.
MAX_CONTRIBUTIONS_PER_DAY = 20

# A repository with fewer than this many KB on disk and no stars is treated as
# filler for the purposes of repository-scale metrics.
MIN_REPO_DISK_USAGE_KB = 12

# Hours (UTC-naive, as reported by the event) counted as "late night".
LATE_NIGHT_HOURS = {22, 23, 0, 1, 2, 3, 4}


def _as_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _total_count(node: Any) -> int:
    if isinstance(node, dict):
        return _as_int(node.get("totalCount"))
    return 0


def _parse_dt(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _gini(values: list[float]) -> float:
    """Inequality of a distribution, 0 (perfectly even) to 1 (all in one bin).

    Used as the consistency measure: an even spread of commits across the year
    is the opposite of a burst.
    """
    clean = sorted(v for v in values if v >= 0)
    n = len(clean)
    total = sum(clean)
    if n == 0 or total == 0:
        return 0.0
    cumulative = 0.0
    for i, v in enumerate(clean, start=1):
        cumulative += i * v
    return max(0.0, min(1.0, (2 * cumulative) / (n * total) - (n + 1) / n))


def _player_number(login: str) -> int:
    """A stable 1-99 'player number' derived from the login.

    Deterministic so a card keeps its number forever, and derived from a hash
    so it carries no ranking meaning.
    """
    digest = hashlib.sha256(login.lower().encode()).hexdigest()
    return int(digest[:8], 16) % 99 + 1


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------


def _calendar_days(calendar: dict[str, Any]) -> list[tuple[date, int]]:
    days: list[tuple[date, int]] = []
    for week in calendar.get("weeks") or []:
        for day in week.get("contributionDays") or []:
            d = day.get("date")
            if not d:
                continue
            try:
                parsed = date.fromisoformat(d)
            except ValueError:
                continue
            days.append((parsed, _as_int(day.get("contributionCount"))))
    days.sort(key=lambda item: item[0])
    return days


def _streaks(days: list[tuple[date, int]]) -> tuple[int, int]:
    """``(longest_streak, current_streak)`` in consecutive active days."""
    longest = current = running = 0
    for _, count in days:
        if count > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0
    current = running
    return longest, current


def _weekly_totals(days: list[tuple[date, int]], *, capped: bool) -> list[int]:
    buckets: dict[tuple[int, int], int] = {}
    for d, count in days:
        value = min(count, MAX_CONTRIBUTIONS_PER_DAY) if capped else count
        key = d.isocalendar()[:2]
        buckets[key] = buckets.get(key, 0) + value
    return [buckets[k] for k in sorted(buckets)]


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------


def _repo_metrics(repos: list[dict[str, Any]]) -> dict[str, Any]:
    stars: list[int] = []
    forks: list[int] = []
    sizes: list[int] = []
    commit_counts: list[int] = []
    language_bytes: dict[str, int] = {}
    language_repos: dict[str, int] = {}
    substantial = 0
    archived = 0
    recently_pushed = 0
    now = datetime.now(UTC)

    for repo in repos:
        star = _as_int(repo.get("stargazerCount"))
        fork = _as_int(repo.get("forkCount"))
        disk = _as_int(repo.get("diskUsage"))
        stars.append(star)
        forks.append(fork)
        sizes.append(disk)

        if repo.get("isArchived"):
            archived += 1
        pushed = _parse_dt(repo.get("pushedAt"))
        if pushed and (now - pushed).days <= 90:
            recently_pushed += 1

        # Anti-gaming: ignore empty placeholder repositories.
        if disk >= MIN_REPO_DISK_USAGE_KB or star > 0:
            substantial += 1

        branch = repo.get("defaultBranchRef") or {}
        target = branch.get("target") or {}
        history = target.get("history") or {}
        commit_counts.append(_as_int(history.get("totalCount")))

        primary = (repo.get("primaryLanguage") or {}).get("name")
        if primary:
            language_repos[primary] = language_repos.get(primary, 0) + 1
        for edge in (repo.get("languages") or {}).get("edges") or []:
            name = (edge.get("node") or {}).get("name")
            if name:
                language_bytes[name] = language_bytes.get(name, 0) + _as_int(edge.get("size"))

    total_bytes = sum(language_bytes.values()) or 1
    language_share = {
        name: round(100 * size / total_bytes, 2)
        for name, size in sorted(language_bytes.items(), key=lambda kv: -kv[1])
    }
    # A language counts toward "breadth" only at 3%+ of written code, so a
    # stray config file does not make somebody a polyglot.
    significant = [name for name, pct in language_share.items() if pct >= 3.0]

    return {
        "repo_count": len(repos),
        "repos_substantial": substantial,
        "repos_archived": archived,
        "repos_pushed_90d": recently_pushed,
        "stars_total": sum(stars),
        "stars_max": max(stars, default=0),
        "stars_median": int(statistics.median(stars)) if stars else 0,
        "forks_total": sum(forks),
        "forks_max": max(forks, default=0),
        "disk_usage_total_kb": sum(sizes),
        "disk_usage_max_kb": max(sizes, default=0),
        "commits_in_top_repo": max(commit_counts, default=0),
        "commits_across_repos": sum(commit_counts),
        "language_bytes": language_bytes,
        "language_share": language_share,
        "language_repos": language_repos,
        "language_count": len(significant),
        "languages_significant": significant,
        "top_language": next(iter(language_share), None),
    }


# ---------------------------------------------------------------------------
# Pull requests
# ---------------------------------------------------------------------------


def _pr_metrics(prs: list[dict[str, Any]], login: str, total_count: int) -> dict[str, Any]:
    merged = 0
    merged_external = 0
    merged_popular = 0
    closed_unmerged = 0
    open_prs = 0
    sizes: list[int] = []
    external_total = 0

    low = login.lower()
    for pr in prs:
        base = pr.get("baseRepository") or {}
        owner = ((base.get("owner") or {}).get("login") or "").lower()
        is_external = bool(owner) and owner != low
        if is_external:
            external_total += 1

        if pr.get("merged") or pr.get("mergedAt"):
            merged += 1
            changed = _as_int(pr.get("additions")) + _as_int(pr.get("deletions"))
            sizes.append(changed)
            if is_external:
                merged_external += 1
                if _as_int(base.get("stargazerCount")) >= 500:
                    merged_popular += 1
        elif pr.get("state") == "CLOSED":
            closed_unmerged += 1
        elif pr.get("state") == "OPEN":
            open_prs += 1

    sampled = len(prs)
    median_size = int(statistics.median(sizes)) if sizes else 0

    # Size-quality balance: reward PRs in the band that reviewers actually
    # merge. Tiny typo fixes and 10k-line dumps both score low.
    if median_size <= 0:
        balance = 0.0
    else:
        ideal = math.log10(250.0)
        actual = math.log10(max(median_size, 1))
        balance = max(0.0, 1.0 - abs(actual - ideal) / 2.0)

    decided = merged + closed_unmerged
    return {
        "prs_total": total_count,
        "prs_sampled": sampled,
        "prs_merged": merged,
        "prs_merged_external": merged_external,
        "prs_merged_popular": merged_popular,
        "prs_closed_unmerged": closed_unmerged,
        "prs_open": open_prs,
        "prs_external_sampled": external_total,
        "pr_merge_rate": round(merged / decided, 4) if decided else 0.0,
        "pr_external_ratio": round(merged_external / merged, 4) if merged else 0.0,
        "pr_median_size": median_size,
        "pr_size_balance": round(balance, 4),
        # Extrapolate the sampled merge rate over the full PR history.
        "prs_merged_estimated": (round(total_count * merged / sampled) if sampled else merged),
    }


# ---------------------------------------------------------------------------
# Events (hour-of-day)
# ---------------------------------------------------------------------------


def _event_metrics(events: list[dict[str, Any]]) -> dict[str, Any]:
    hours: list[int] = []
    weekend = 0
    push_events = 0
    for event in events:
        created = _parse_dt(event.get("created_at"))
        if created is None:
            continue
        hours.append(created.hour)
        if created.weekday() >= 5:
            weekend += 1
        if event.get("type") == "PushEvent":
            push_events += 1

    total = len(hours)
    late = sum(1 for h in hours if h in LATE_NIGHT_HOURS)
    histogram = [0] * 24
    for h in hours:
        histogram[h] += 1

    return {
        "events_sampled": total,
        "events_push": push_events,
        "late_night_ratio": round(late / total, 4) if total else 0.0,
        "weekend_ratio": round(weekend / total, 4) if total else 0.0,
        "hour_histogram": histogram,
        "peak_hour": max(range(24), key=lambda h: histogram[h]) if total else None,
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def normalize_profile(bundle: dict[str, Any]) -> dict[str, Any]:
    """Flatten a ``fetch_profile_bundle`` result into scoring metrics."""
    core = bundle.get("core") or {}
    extras = bundle.get("extras") or {}
    login = core.get("login") or ""

    contrib = core.get("contributionsCollection") or {}
    calendar = contrib.get("contributionCalendar") or {}
    days = _calendar_days(calendar)

    raw_daily = [c for _, c in days]
    capped_daily = [min(c, MAX_CONTRIBUTIONS_PER_DAY) for c in raw_daily]
    active_days = sum(1 for c in raw_daily if c > 0)
    weekly_capped = _weekly_totals(days, capped=True)
    active_weeks = sum(1 for w in weekly_capped if w > 0)
    longest_streak, current_streak = _streaks(days)

    # Burst ratio: share of the year's capped contributions that fall in the
    # busiest four weeks. Above ~0.6 the pattern is a burst, not a habit.
    top_weeks = sorted(weekly_capped, reverse=True)[:4]
    total_capped = sum(weekly_capped) or 1
    burst_ratio = round(sum(top_weeks) / total_capped, 4)

    repos = (core.get("topRepositories") or {}).get("nodes") or []
    repo_stats = _repo_metrics([r for r in repos if r])

    pr_nodes = (core.get("pullRequests") or {}).get("nodes") or []
    pr_stats = _pr_metrics(
        [p for p in pr_nodes if p], login, _total_count(core.get("pullRequests"))
    )

    event_stats = _event_metrics(bundle.get("events") or [])

    commit_repos = contrib.get("commitContributionsByRepository") or []
    external_commit_repos = sum(
        1
        for entry in commit_repos
        if ((entry.get("repository") or {}).get("owner") or {}).get("login", "").lower()
        != login.lower()
    )
    review_repos = contrib.get("pullRequestReviewContributionsByRepository") or []

    created_at = _parse_dt(core.get("createdAt"))
    account_age_days = (datetime.now(UTC) - created_at).days if created_at else 0

    location = core.get("location")
    country, country_name = infer_country(location)
    orgs = (core.get("organizations") or {}).get("nodes") or []
    organization = (core.get("company") or "").strip().lstrip("@") or (
        (orgs[0] or {}).get("login") if orgs else None
    )

    metrics: dict[str, Any] = {
        # --- identity -------------------------------------------------------
        "login": login,
        "github_id": _as_int(core.get("databaseId")),
        "name": core.get("name"),
        "bio": core.get("bio"),
        "avatar_url": core.get("avatarUrl"),
        "company": core.get("company"),
        "location_raw": location,
        "website": core.get("websiteUrl"),
        "twitter": core.get("twitterUsername"),
        "country": country,
        "country_name": country_name,
        "organization": organization[:160] if organization else None,
        "is_hireable": bool(core.get("isHireable")),
        "account_created_at": core.get("createdAt"),
        "account_age_days": account_age_days,
        "account_age_years": round(account_age_days / 365.25, 2),
        "player_number": _player_number(login or "sigil"),
        # --- social ---------------------------------------------------------
        "followers": _total_count(core.get("followers")),
        "following": _total_count(core.get("following")),
        "gists": _total_count(core.get("gists")),
        "organizations_count": len(orgs),
        "organizations": [o.get("login") for o in orgs if o],
        # --- contributions ---------------------------------------------------
        "window_days": _as_int(bundle.get("window_days"), 365),
        "contributions_total": _as_int(calendar.get("totalContributions")),
        # One row per calendar year the account has existed for, newest last.
        # Feeds the season-history chart; not scored.
        "contributions_by_year": bundle.get("yearly") or [],
        "contributions_capped": sum(capped_daily),
        "contributions_private": _as_int(contrib.get("restrictedContributionsCount")),
        "has_any_contributions": bool(contrib.get("hasAnyContributions")),
        "commits_12mo": _as_int(contrib.get("totalCommitContributions")),
        "pr_contributions_12mo": _as_int(contrib.get("totalPullRequestContributions")),
        "review_contributions_12mo": _as_int(contrib.get("totalPullRequestReviewContributions")),
        "issue_contributions_12mo": _as_int(contrib.get("totalIssueContributions")),
        "repo_contributions_12mo": _as_int(contrib.get("totalRepositoryContributions")),
        "active_days": active_days,
        "active_weeks": active_weeks,
        "total_weeks": len(weekly_capped),
        "longest_streak": longest_streak,
        "current_streak": current_streak,
        "max_day": max(raw_daily, default=0),
        "mean_active_day": (round(sum(capped_daily) / active_days, 2) if active_days else 0.0),
        "weekly_totals": weekly_capped,
        "weekly_gini": round(_gini([float(w) for w in weekly_capped]), 4),
        "burst_ratio": burst_ratio,
        "commit_repos_count": len(commit_repos),
        "commit_repos_external": external_commit_repos,
        "review_repos_count": len(review_repos),
        "repos_contributed_to": _total_count(core.get("repositoriesContributedTo")),
        "issues_opened_total": _total_count(core.get("issues")),
        # --- community -------------------------------------------------------
        "foreign_issues_on_own_repos": _as_int(bundle.get("foreign_issues")),
        "sponsors": _total_count(extras.get("sponsors")),
        "sponsoring": _total_count(extras.get("sponsoring")),
        "discussions_started": _total_count(extras.get("repositoryDiscussions")),
        "discussion_comments": _total_count(extras.get("repositoryDiscussionComments")),
        "starred_repositories": _total_count(extras.get("starredRepositories")),
    }

    metrics.update(repo_stats)
    metrics.update(pr_stats)
    metrics.update(event_stats)

    # Anti-gaming flags, carried through to the snapshot so the DATA tab can
    # say plainly what was discounted and why.
    metrics["flags"] = {
        "capped_days": sum(1 for c in raw_daily if c > MAX_CONTRIBUTIONS_PER_DAY),
        "contributions_discarded_by_cap": sum(raw_daily) - sum(capped_daily),
        "burst_pattern": burst_ratio > 0.6 and active_weeks < 20,
        "low_substance_repos": repo_stats["repo_count"] - repo_stats["repos_substantial"],
        "thin_history": account_age_days < 180,
        "no_public_activity": metrics["contributions_total"] == 0 and repo_stats["repo_count"] == 0,
    }
    return metrics
