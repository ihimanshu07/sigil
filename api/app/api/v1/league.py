"""Weekly championship endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, RateLimited
from app.schemas.card import LeagueOut
from app.services import league

router = APIRouter(tags=["league"])


@router.get(
    "/league",
    response_model=LeagueOut,
    summary="Weekly leaderboard",
    description=(
        "Points for the current or a past week. Scope by `global`, `country`, "
        "`org` or `language`. With a scope but no `value`, the response lists "
        "the available groups so the UI can offer a picker."
    ),
)
async def get_league(
    session: DbSession,
    _: RateLimited,
    scope: Annotated[str, Query(pattern="^(global|country|org|language)$")] = "global",
    value: Annotated[
        str | None, Query(description="Country code, organization or language.")
    ] = None,
    season: Annotated[str | None, Query(description="Season slug, e.g. 2026-w51.")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    target = await league.get_season(session, season)
    board = await league.leaderboard(
        session, season=target, scope=scope, value=value, limit=limit, offset=offset
    )
    board["scoring"] = {
        "points_per_rating_point_gained": league.POINTS_PER_RATING_GAIN,
        "points_per_versus_win": league.POINTS_PER_WIN,
        "points_per_versus_draw": league.POINTS_PER_DRAW,
        "explanation": (
            "Points come from rating gained since the week opened, plus three "
            "points per head-to-head win and one per draw. Rating gains are "
            "counted in points, so improving from 40 to 50 is worth exactly as "
            "much as improving from 80 to 90."
        ),
    }
    return board


@router.get(
    "/league/seasons",
    summary="Past and present seasons",
)
async def get_seasons(session: DbSession, _: RateLimited) -> dict:
    # Open this week's season if nothing has yet. Otherwise a fresh
    # deployment reports no active season until somebody happens to race,
    # which reads as "the league is broken" rather than "the league is new".
    active = await league.get_or_create_active_season(session)
    seasons = await league.list_seasons(session)
    return {
        "seasons": [league.season_dict(s) for s in seasons],
        "active": league.season_dict(active),
    }


@router.get(
    "/league/standing/{username}",
    summary="One profile's standing this week",
)
async def get_standing(
    session: DbSession,
    _: RateLimited,
    username: str,
    season: Annotated[str | None, Query()] = None,
) -> dict:
    from app.services.validation import normalize_login

    target = await league.get_season(session, season)
    login = normalize_login(username)
    standing = await league.profile_standing(session, target, login.lower())
    if standing is None:
        return {
            "login": login,
            "standing": None,
            "message": (
                f"@{login} has no points this week yet. Points are earned by "
                "raising your rating or winning a race."
            ),
        }
    return {"login": login, "standing": standing, "message": None}
