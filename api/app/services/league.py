"""The weekly championship.

Points come from two places and are kept apart so the league page can show its
working:

* **Rating points** — the rating gained since the season opened, so improving
  from 40 to 50 is worth exactly as much as improving from 80 to 90.
* **Versus points** — three points per head-to-head win, one for a draw.

A season is one ISO week. The worker closes the old week, freezes its podium
and opens the next one.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.core.logging import get_logger
from app.models import GitHubProfile, LeaguePoint, LeagueSeason, ScoreSnapshot

log = get_logger("sigil.league")

POINTS_PER_RATING_GAIN = 1.0
POINTS_PER_WIN = 3.0
POINTS_PER_DRAW = 1.0

SCOPES = ("global", "country", "org", "language")


def season_bounds(when: datetime | None = None) -> tuple[int, int, date, date]:
    """``(iso_year, iso_week, monday, sunday)`` for the week containing ``when``."""
    moment = (when or datetime.now(UTC)).date()
    iso_year, iso_week, iso_weekday = moment.isocalendar()
    monday = moment - timedelta(days=iso_weekday - 1)
    return iso_year, iso_week, monday, monday + timedelta(days=6)


async def get_or_create_active_season(
    session: AsyncSession, when: datetime | None = None
) -> LeagueSeason:
    iso_year, iso_week, starts, ends = season_bounds(when)
    existing = (
        await session.execute(
            select(LeagueSeason).where(
                LeagueSeason.iso_year == iso_year, LeagueSeason.iso_week == iso_week
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    season = LeagueSeason(
        slug=f"{iso_year}-w{iso_week:02d}",
        label=f"Week {iso_week}, {iso_year}",
        iso_year=iso_year,
        iso_week=iso_week,
        starts_on=starts,
        ends_on=ends,
        is_active=True,
    )
    session.add(season)
    await session.flush()
    log.info("season_opened", slug=season.slug)
    return season


async def get_season(session: AsyncSession, slug: str | None) -> LeagueSeason:
    if slug in (None, "", "current"):
        return await get_or_create_active_season(session)
    season = (
        await session.execute(select(LeagueSeason).where(LeagueSeason.slug == slug))
    ).scalar_one_or_none()
    if season is None:
        raise NotFound("No season with that identifier.")
    return season


async def list_seasons(session: AsyncSession, *, limit: int = 26) -> list[LeagueSeason]:
    rows = (
        (
            await session.execute(
                select(LeagueSeason)
                .order_by(LeagueSeason.iso_year.desc(), LeagueSeason.iso_week.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def record_rating_progress(
    session: AsyncSession,
    profile: GitHubProfile,
    snapshot: ScoreSnapshot,
    *,
    season: LeagueSeason | None = None,
) -> LeaguePoint:
    """Update a profile's standing after a new snapshot."""
    season = season or await get_or_create_active_season(session)
    entry = await _get_or_create_entry(session, season, profile)

    if entry.rating_start is None:
        # First snapshot of the week establishes the baseline. Prefer the last
        # snapshot from before the season opened, so a week's gain is measured
        # from where the profile actually started.
        baseline = (
            await session.execute(
                select(ScoreSnapshot.rating)
                .where(
                    ScoreSnapshot.profile_id == profile.id,
                    ScoreSnapshot.computed_at
                    < datetime.combine(season.starts_on, datetime.min.time(), tzinfo=UTC),
                )
                .order_by(ScoreSnapshot.computed_at.desc())
                .limit(1)
            )
        ).scalar()
        entry.rating_start = int(baseline) if baseline is not None else snapshot.rating

    entry.rating_now = snapshot.rating
    entry.rating_delta = max(0, snapshot.rating - int(entry.rating_start or 0))
    entry.rating_points = Decimal(str(round(entry.rating_delta * POINTS_PER_RATING_GAIN, 2)))
    entry.country = profile.country
    entry.country_name = profile.country_name
    entry.organization = profile.organization
    entry.language = profile.top_language
    entry.avatar_url = profile.avatar_url
    entry.points = Decimal(str(round(float(entry.rating_points) + float(entry.versus_points), 2)))
    await session.flush()
    return entry


async def record_versus_result(
    session: AsyncSession,
    profile: GitHubProfile,
    *,
    won: bool,
    drawn: bool = False,
    season: LeagueSeason | None = None,
) -> LeaguePoint:
    season = season or await get_or_create_active_season(session)
    entry = await _get_or_create_entry(session, season, profile)

    if drawn:
        entry.versus_points = Decimal(str(round(float(entry.versus_points) + POINTS_PER_DRAW, 2)))
    elif won:
        entry.versus_wins += 1
        entry.versus_points = Decimal(str(round(float(entry.versus_points) + POINTS_PER_WIN, 2)))
    else:
        entry.versus_losses += 1

    entry.points = Decimal(str(round(float(entry.rating_points) + float(entry.versus_points), 2)))
    await session.flush()
    return entry


async def _get_or_create_entry(
    session: AsyncSession, season: LeagueSeason, profile: GitHubProfile
) -> LeaguePoint:
    entry = (
        await session.execute(
            select(LeaguePoint).where(
                LeaguePoint.season_id == season.id,
                LeaguePoint.login_lower == profile.login_lower,
            )
        )
    ).scalar_one_or_none()
    if entry is not None:
        return entry

    entry = LeaguePoint(
        season_id=season.id,
        profile_id=profile.id,
        login_lower=profile.login_lower,
        display_login=profile.login,
        avatar_url=profile.avatar_url,
        country=profile.country,
        country_name=profile.country_name,
        organization=profile.organization,
        language=profile.top_language,
    )
    session.add(entry)
    await session.flush()
    return entry


async def leaderboard(
    session: AsyncSession,
    *,
    season: LeagueSeason,
    scope: str = "global",
    value: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """One page of a leaderboard for a scope.

    With ``scope`` set but no ``value``, the response lists the available
    groups (countries, organizations, languages) with their sizes instead of
    rows, so the UI can offer a picker without a second endpoint.
    """
    if scope not in SCOPES:
        raise NotFound(f"Unknown leaderboard scope '{scope}'.")

    column = {
        "country": LeaguePoint.country,
        "org": LeaguePoint.organization,
        "language": LeaguePoint.language,
    }.get(scope)

    if column is not None and not value:
        groups = (
            await session.execute(
                select(column, func.count(LeaguePoint.id), func.max(LeaguePoint.points))
                .where(LeaguePoint.season_id == season.id, column.isnot(None))
                .group_by(column)
                .order_by(func.count(LeaguePoint.id).desc())
                .limit(100)
            )
        ).all()
        return {
            "season": season_dict(season),
            "scope": scope,
            "value": None,
            "groups": [
                {"value": g[0], "members": int(g[1]), "top_points": float(g[2] or 0)}
                for g in groups
            ],
            "entries": [],
            "total": 0,
        }

    query = select(LeaguePoint).where(LeaguePoint.season_id == season.id)
    count_query = select(func.count(LeaguePoint.id)).where(LeaguePoint.season_id == season.id)
    if column is not None and value:
        query = query.where(column == value)
        count_query = count_query.where(column == value)

    total = int((await session.execute(count_query)).scalar() or 0)
    rows = (
        (
            await session.execute(
                query.order_by(
                    LeaguePoint.points.desc(),
                    LeaguePoint.rating_delta.desc(),
                    LeaguePoint.login_lower.asc(),
                )
                .offset(offset)
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )

    return {
        "season": season_dict(season),
        "scope": scope,
        "value": value,
        "groups": [],
        "entries": [
            {
                "position": offset + index,
                "login": row.display_login,
                "avatar_url": row.avatar_url,
                "points": float(row.points),
                "rating_points": float(row.rating_points),
                "versus_points": float(row.versus_points),
                "rating_start": row.rating_start,
                "rating_now": row.rating_now,
                "rating_delta": row.rating_delta,
                "versus_wins": row.versus_wins,
                "versus_losses": row.versus_losses,
                "country": row.country,
                "country_name": row.country_name,
                "organization": row.organization,
                "language": row.language,
            }
            for index, row in enumerate(rows, start=1)
        ],
        "total": total,
    }


def season_dict(season: LeagueSeason) -> dict[str, Any]:
    return {
        "slug": season.slug,
        "label": season.label,
        "iso_year": season.iso_year,
        "iso_week": season.iso_week,
        "starts_on": season.starts_on.isoformat(),
        "ends_on": season.ends_on.isoformat(),
        "is_active": season.is_active,
        "closed_at": season.closed_at.isoformat() if season.closed_at else None,
    }


async def close_season(session: AsyncSession, season: LeagueSeason) -> LeagueSeason:
    """Freeze a finished week's podium and mark it closed."""
    board = await leaderboard(session, season=season, scope="global", limit=10)
    season.final_standings = {"top": board["entries"], "total": board["total"]}
    season.is_active = False
    season.closed_at = datetime.now(UTC)
    await session.flush()
    log.info("season_closed", slug=season.slug, entries=board["total"])
    return season


async def profile_standing(
    session: AsyncSession, season: LeagueSeason, login_lower: str
) -> dict[str, Any] | None:
    """One profile's row plus its global position, for the card page."""
    entry = (
        await session.execute(
            select(LeaguePoint).where(
                LeaguePoint.season_id == season.id, LeaguePoint.login_lower == login_lower
            )
        )
    ).scalar_one_or_none()
    if entry is None:
        return None

    ahead = int(
        (
            await session.execute(
                select(func.count(LeaguePoint.id)).where(
                    LeaguePoint.season_id == season.id, LeaguePoint.points > entry.points
                )
            )
        ).scalar()
        or 0
    )
    return {
        "season": season_dict(season),
        "position": ahead + 1,
        "points": float(entry.points),
        "rating_points": float(entry.rating_points),
        "versus_points": float(entry.versus_points),
        "rating_delta": entry.rating_delta,
        "versus_wins": entry.versus_wins,
        "versus_losses": entry.versus_losses,
    }


async def rollover(session: AsyncSession) -> tuple[LeagueSeason | None, LeagueSeason]:
    """Close any finished season and open the current one.

    Called by the worker at 00:00 UTC on Monday, but written to be safe at any
    hour: it closes whatever has expired and returns the active season, so a
    missed run simply catches up on the next one.
    """
    _, _, starts_on, _ = season_bounds()

    expired = (
        (
            await session.execute(
                select(LeagueSeason).where(
                    LeagueSeason.is_active.is_(True),
                    LeagueSeason.starts_on < starts_on,
                )
            )
        )
        .scalars()
        .all()
    )

    closed: LeagueSeason | None = None
    for season in expired:
        closed = await close_season(session, season)

    opened = await get_or_create_active_season(session)
    await session.flush()
    return closed, opened
