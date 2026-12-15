"""Scouting: fetch a profile, score it, store it.

The read path is deliberately layered so a visitor is never left waiting on
GitHub:

1. a fresh snapshot in Postgres is served immediately;
2. a stale snapshot is served immediately *and* a refresh is queued;
3. only a profile we have never seen blocks on the GitHub API.

That is what keeps the app usable inside GitHub's rate limits.
"""

from __future__ import annotations

import hashlib
import itertools
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.awards.catalogue import evaluate as evaluate_awards
from app.core.cache import cache_delete, cache_get_json, cache_set_json
from app.core.config import settings
from app.core.logging import get_logger
from app.github.client import GitHubClient, get_github_client
from app.github.normalize import normalize_profile
from app.models import GitHubProfile, Match, ScoreSnapshot, ScoutRequest, UserAward
from app.scoring.engine import ScoreCard, score_profile
from app.scoring.population import get_distribution
from app.services.validation import normalize_login

log = get_logger("sigil.scout")


def _snapshot_cache_key(login_lower: str) -> str:
    return f"scout:snapshot:{login_lower}"


def _hash_ip(ip: str | None) -> str | None:
    if not ip:
        return None
    return hashlib.sha256(f"{settings.secret_key}:{ip}".encode()).hexdigest()[:48]


class ScoutResult:
    """A scored profile plus how it was obtained."""

    def __init__(
        self,
        *,
        profile: GitHubProfile,
        snapshot: ScoreSnapshot,
        from_cache: bool,
        refreshing: bool = False,
    ) -> None:
        self.profile = profile
        self.snapshot = snapshot
        self.from_cache = from_cache
        self.refreshing = refreshing


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------


async def get_profile(session: AsyncSession, login: str) -> GitHubProfile | None:
    return (
        await session.execute(
            select(GitHubProfile).where(
                GitHubProfile.login_lower == login.lower(),
                GitHubProfile.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()


async def get_current_snapshot(
    session: AsyncSession, profile_id: uuid.UUID
) -> ScoreSnapshot | None:
    return (
        await session.execute(
            select(ScoreSnapshot)
            .where(ScoreSnapshot.profile_id == profile_id, ScoreSnapshot.is_current.is_(True))
            .order_by(ScoreSnapshot.computed_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def snapshot_history(
    session: AsyncSession, profile_id: uuid.UUID, *, weeks: int = 12
) -> list[ScoreSnapshot]:
    """Most recent snapshots, oldest first — the 12-week trend series."""
    since = datetime.now(UTC) - timedelta(weeks=weeks + 1)
    rows = (
        (
            await session.execute(
                select(ScoreSnapshot)
                .where(ScoreSnapshot.profile_id == profile_id, ScoreSnapshot.computed_at >= since)
                .order_by(ScoreSnapshot.computed_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


def is_stale(snapshot: ScoreSnapshot | None) -> bool:
    if snapshot is None:
        return True
    age = datetime.now(UTC) - snapshot.computed_at.replace(tzinfo=UTC)
    return age.total_seconds() > settings.scout_cache_ttl_seconds


# ---------------------------------------------------------------------------
# The scout itself
# ---------------------------------------------------------------------------


async def scout(
    session: AsyncSession,
    raw_login: str,
    *,
    force: bool = False,
    client: GitHubClient | None = None,
    trigger: str = "on_demand",
    ip: str | None = None,
    user_agent: str | None = None,
    source: str = "web",
    include_private: bool = False,
) -> ScoutResult:
    """Return a scored profile, fetching from GitHub only when necessary."""
    login = normalize_login(raw_login)
    login_lower = login.lower()
    started = datetime.now(UTC)

    profile = await get_profile(session, login_lower)
    snapshot = await get_current_snapshot(session, profile.id) if profile else None

    if profile and snapshot and not force and not is_stale(snapshot):
        await _record_request(
            session,
            login_lower,
            ip,
            user_agent,
            source,
            cache_hit=True,
            status="ok",
            started=started,
        )
        return ScoutResult(profile=profile, snapshot=snapshot, from_cache=True)

    # Serve stale data while a refresh happens in the background, so a popular
    # profile never blocks on GitHub during traffic.
    if profile and snapshot and not force and trigger == "on_demand":
        queued = await _queue_refresh(login)
        if queued:
            await _record_request(
                session,
                login_lower,
                ip,
                user_agent,
                source,
                cache_hit=True,
                status="stale_served",
                started=started,
            )
            return ScoutResult(profile=profile, snapshot=snapshot, from_cache=True, refreshing=True)

    gh = client or get_github_client()
    try:
        bundle = await gh.fetch_profile_bundle(login)
    except Exception as exc:
        await _record_request(
            session,
            login_lower,
            ip,
            user_agent,
            source,
            cache_hit=False,
            status=type(exc).__name__,
            started=started,
        )
        # A cached card beats an error page.
        if profile and snapshot:
            log.warning("scout_serving_stale_after_error", login=login, error=str(exc))
            return ScoutResult(
                profile=profile, snapshot=snapshot, from_cache=True, refreshing=False
            )
        raise

    metrics = normalize_profile(bundle)
    if include_private:
        # Opt-in only: fold the aggregate private contribution count into the
        # volume metrics. Repository names are never read or stored.
        private = int(metrics.get("contributions_private") or 0)
        metrics["contributions_capped"] = int(metrics["contributions_capped"]) + private
        metrics["includes_private"] = True

    distribution = await get_distribution()
    card = score_profile(metrics, distribution)

    profile = await _upsert_profile(session, profile, metrics, bundle)
    snapshot = await _store_snapshot(session, profile, card, trigger=trigger)
    await _store_awards(session, profile, metrics, card)
    await session.flush()

    await cache_delete(_snapshot_cache_key(login_lower))
    await _record_request(
        session,
        login_lower,
        ip,
        user_agent,
        source,
        cache_hit=False,
        status="ok",
        started=started,
    )
    log.info("scout_complete", login=login, rating=card.rating, tier=card.tier)
    return ScoutResult(profile=profile, snapshot=snapshot, from_cache=False)


async def _queue_refresh(login: str) -> bool:
    """Ask the worker to re-scout. Returns False if no queue is reachable."""
    try:
        from app.tasks.queue import enqueue

        return await enqueue("refresh_profile", login)
    except Exception as exc:
        log.info("scout_queue_unavailable", login=login, error=str(exc))
        return False


async def _upsert_profile(
    session: AsyncSession,
    existing: GitHubProfile | None,
    metrics: dict[str, Any],
    bundle: dict[str, Any],
) -> GitHubProfile:
    created = bundle.get("core", {}).get("createdAt")
    fields = {
        "github_id": int(metrics.get("github_id") or 0),
        "login": metrics["login"],
        "login_lower": metrics["login"].lower(),
        "name": metrics.get("name"),
        "bio": metrics.get("bio"),
        "avatar_url": metrics.get("avatar_url"),
        "company": metrics.get("company"),
        "location_raw": metrics.get("location_raw"),
        "website": metrics.get("website"),
        "twitter": metrics.get("twitter"),
        "country": metrics.get("country"),
        "country_name": metrics.get("country_name"),
        "organization": metrics.get("organization"),
        "top_language": metrics.get("top_language"),
        "is_organization": False,
        "is_bot": False,
        "is_hireable": bool(metrics.get("is_hireable")),
        "followers": int(metrics.get("followers") or 0),
        "following": int(metrics.get("following") or 0),
        "public_repos": int(metrics.get("repo_count") or 0),
        "github_created_at": (
            datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None
        ),
        "player_number": int(metrics.get("player_number") or 1),
        "last_fetched_at": datetime.now(UTC),
    }

    if existing is None:
        profile = GitHubProfile(**fields)
        session.add(profile)
        await session.flush()
        return profile

    for key, value in fields.items():
        setattr(existing, key, value)
    existing.deleted_at = None
    await session.flush()
    return existing


async def _store_snapshot(
    session: AsyncSession, profile: GitHubProfile, card: ScoreCard, *, trigger: str
) -> ScoreSnapshot:
    # Only one snapshot per profile is current.
    await session.execute(
        update(ScoreSnapshot)
        .where(ScoreSnapshot.profile_id == profile.id, ScoreSnapshot.is_current.is_(True))
        .values(is_current=False)
    )

    iso = card.computed_at.isocalendar()
    snapshot = ScoreSnapshot(
        profile_id=profile.id,
        login_lower=profile.login_lower,
        rating=card.rating,
        tier=card.tier,
        tier_stars=card.tier_stars,
        archetype=card.archetype,
        archetype_slug=card.archetype_slug,
        drv=card.stats["DRV"],
        gun=card.stats["GUN"],
        stl=card.stats["STL"],
        hst=card.stats["HST"],
        rpt=card.stats["RPT"],
        cha=card.stats["CHA"],
        stat_details=card.stat_details,
        raw_metrics=card.raw_metrics,
        percentiles=card.percentiles,
        penalties=card.penalties,
        languages=card.languages,
        weights=card.weights,
        engine_version=card.engine_version,
        population_size=card.population_size,
        is_current=True,
        trigger=trigger,
        computed_at=card.computed_at,
        iso_year=iso[0],
        iso_week=iso[1],
    )
    session.add(snapshot)
    await session.flush()

    # The cached population summary is now out of date.
    from app.services.percentiles import invalidate_population_summary

    await invalidate_population_summary()
    return snapshot


async def _store_awards(
    session: AsyncSession, profile: GitHubProfile, metrics: dict[str, Any], card: ScoreCard
) -> None:
    context = await award_context(session, profile, card)
    states = evaluate_awards(metrics, context)

    existing = {
        row.award_slug: row
        for row in (
            await session.execute(select(UserAward).where(UserAward.profile_id == profile.id))
        ).scalars()
    }

    now = datetime.now(UTC)
    for state in states:
        row = existing.get(state["slug"])
        if row is None:
            session.add(
                UserAward(
                    profile_id=profile.id,
                    award_slug=state["slug"],
                    unlocked=state["unlocked"],
                    progress=state["progress"],
                    target=state["target"],
                    unlocked_at=now if state["unlocked"] else None,
                )
            )
            continue
        row.progress = state["progress"]
        row.target = state["target"]
        # Awards are never taken away once earned.
        if state["unlocked"] and not row.unlocked:
            row.unlocked = True
            row.unlocked_at = now


async def award_context(
    session: AsyncSession, profile: GitHubProfile, card: ScoreCard | None = None
) -> dict[str, Any]:
    """Facts awards need that are not in the metrics: match record, rating,
    best weekly gain."""
    wins = int(
        (
            await session.execute(
                select(func.count(Match.id)).where(Match.winner == profile.login_lower)
            )
        ).scalar()
        or 0
    )
    sweeps = int(
        (
            await session.execute(
                select(func.count(Match.id)).where(
                    Match.winner == profile.login_lower,
                    ((Match.login_a == profile.login_lower) & (Match.sectors_a == 6))
                    | ((Match.login_b == profile.login_lower) & (Match.sectors_b == 6)),
                )
            )
        ).scalar()
        or 0
    )

    ratings = list(
        (
            await session.execute(
                select(ScoreSnapshot.rating)
                .where(ScoreSnapshot.profile_id == profile.id)
                .order_by(ScoreSnapshot.computed_at.asc())
            )
        ).scalars()
    )
    if card:
        ratings.append(card.rating)
    best_gain = 0
    for earlier, later in itertools.pairwise(ratings):
        best_gain = max(best_gain, later - earlier)

    return {
        "rating": card.rating if card else 0,
        "versus_wins": wins,
        "clean_sweeps": sweeps,
        "best_weekly_gain": best_gain,
        "country_top10_weeks": 0,
    }


async def _record_request(
    session: AsyncSession,
    login_lower: str,
    ip: str | None,
    user_agent: str | None,
    source: str,
    *,
    cache_hit: bool,
    status: str,
    started: datetime,
) -> None:
    duration = int((datetime.now(UTC) - started).total_seconds() * 1000)
    session.add(
        ScoutRequest(
            login_lower=login_lower,
            ip_hash=_hash_ip(ip),
            user_agent=(user_agent or "")[:255] or None,
            source=source,
            cache_hit=cache_hit,
            status=status[:24],
            duration_ms=duration,
            created_at=started,
        )
    )
    await cache_delete("stats:cards_rated")


async def cards_rated_count(session: AsyncSession) -> int:
    """Distinct profiles ever scored — the home page's live counter."""
    cached = await cache_get_json("stats:cards_rated")
    if isinstance(cached, int):
        return cached
    count = int(
        (
            await session.execute(select(func.count(func.distinct(ScoreSnapshot.profile_id))))
        ).scalar()
        or 0
    )
    await cache_set_json("stats:cards_rated", count, 60)
    return count


# ---------------------------------------------------------------------------
# Background sweeps
# ---------------------------------------------------------------------------


async def stale_logins(session: AsyncSession, *, limit: int = 50) -> list[str]:
    """Profiles whose current card has gone stale, oldest first.

    Used by the worker's periodic sweep. Ordering by age means a profile is
    never starved: the longest-neglected card is always next in line.
    """
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.scout_cache_ttl_seconds)
    rows = (
        (
            await session.execute(
                select(GitHubProfile.login)
                .join(ScoreSnapshot, ScoreSnapshot.profile_id == GitHubProfile.id)
                .where(
                    GitHubProfile.deleted_at.is_(None),
                    ScoreSnapshot.is_current.is_(True),
                    ScoreSnapshot.computed_at < cutoff,
                )
                .order_by(ScoreSnapshot.computed_at.asc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def ensure_weekly_snapshot(session: AsyncSession, login: str) -> bool:
    """Guarantee this profile has a snapshot in the current ISO week.

    The card's twelve-week trend reads one point per week; without this a
    profile nobody visited would show a gap rather than a flat line, which
    reads as "no data" when the truth is "no change".
    """
    profile = await get_profile(session, login)
    if profile is None:
        return False

    now = datetime.now(UTC)
    iso_year, iso_week, _ = now.isocalendar()
    existing = (
        await session.execute(
            select(func.count())
            .select_from(ScoreSnapshot)
            .where(
                ScoreSnapshot.profile_id == profile.id,
                ScoreSnapshot.iso_year == iso_year,
                ScoreSnapshot.iso_week == iso_week,
            )
        )
    ).scalar_one()
    if existing:
        return False

    await scout(session, profile.login, force=True, trigger="weekly", source="worker")
    return True
