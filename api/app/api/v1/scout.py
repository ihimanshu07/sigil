"""Scouting and card endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import DbSession, OptionalUser, ScoutRateLimited
from app.api.presenters import card_dict, history_dict
from app.core.errors import ProfileNotFound
from app.schemas.card import CardOut, HistoryOut
from app.services import percentiles, scout, versus
from app.services.themes import DEFAULT_THEME
from app.services.validation import normalize_login

router = APIRouter(tags=["cards"])


async def _assemble(
    session: DbSession,
    result: scout.ScoutResult,
    theme: str,
) -> dict:
    population = await percentiles.rank_against_population(session, result.snapshot)
    record = await versus.match_record(session, result.profile.login_lower)
    rank = await percentiles.rating_rank(session, result.snapshot.rating)
    return card_dict(
        result.profile,
        result.snapshot,
        theme=theme,
        from_cache=result.from_cache,
        refreshing=result.refreshing,
        population_percentiles=population,
        record=record,
        rank=rank,
    )


@router.get(
    "/scout/{username}",
    response_model=CardOut,
    summary="Scout a profile",
    description=(
        "Score a GitHub profile. A cached snapshot is returned immediately when "
        "one is fresh; a stale snapshot is returned straight away with "
        "`refreshing: true` while a background refresh runs. Pass `force=true` "
        "to insist on a live fetch."
    ),
)
async def scout_profile(
    request: Request,
    session: DbSession,
    user: OptionalUser,
    _: ScoutRateLimited,
    username: str,
    force: Annotated[bool, Query(description="Bypass the cache.")] = False,
    theme: Annotated[str, Query(description="Theme slug for the image URLs.")] = DEFAULT_THEME,
) -> dict:
    include_private = bool(
        user and user.include_private and user.login.lower() == normalize_login(username).lower()
    )
    result = await scout.scout(
        session,
        username,
        force=force,
        ip=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
        source="api" if request.url.path.startswith("/api") else "web",
        include_private=include_private,
    )
    return await _assemble(session, result, theme)


@router.get(
    "/cards/{username}",
    response_model=CardOut,
    summary="Read a stored card",
    description=(
        "Return the stored card without contacting GitHub. 404 if the profile "
        "has never been scouted — call `/scout/{username}` first."
    ),
)
async def read_card(
    session: DbSession,
    username: str,
    theme: Annotated[str, Query()] = DEFAULT_THEME,
) -> dict:
    login = normalize_login(username)
    profile = await scout.get_profile(session, login)
    snapshot = await scout.get_current_snapshot(session, profile.id) if profile else None
    if profile is None or snapshot is None:
        raise ProfileNotFound(
            f"@{login} has not been scouted yet. Scout the profile to create a card."
        )
    result = scout.ScoutResult(profile=profile, snapshot=snapshot, from_cache=True)
    return await _assemble(session, result, theme)


@router.get(
    "/cards/{username}/history",
    response_model=HistoryOut,
    summary="Rating and stat history",
    description="Weekly snapshots, oldest first — the series behind the trend charts.",
)
async def read_history(
    session: DbSession,
    username: str,
    weeks: Annotated[int, Query(ge=1, le=52)] = 12,
) -> dict:
    login = normalize_login(username)
    profile = await scout.get_profile(session, login)
    if profile is None:
        raise ProfileNotFound(f"@{login} has not been scouted yet.")
    snapshots = await scout.snapshot_history(session, profile.id, weeks=weeks)
    return history_dict(profile.login, snapshots, weeks)


@router.delete(
    "/cards/{username}",
    summary="Delete a card and its data",
    description=(
        "Remove a profile, every snapshot, card record and award. Only the owner "
        "of the GitHub account may do this, and it is irreversible."
    ),
)
async def delete_card(session: DbSession, username: str, user: OptionalUser) -> dict:
    from app.core.errors import Forbidden, Unauthorized

    login = normalize_login(username)
    if user is None:
        raise Unauthorized("Sign in with GitHub to delete your card.")
    if user.login.lower() != login.lower():
        raise Forbidden("You can only delete your own card.")

    profile = await scout.get_profile(session, login)
    if profile is None:
        raise ProfileNotFound(f"@{login} has no stored data.")

    await session.delete(profile)
    return {
        "deleted": True,
        "login": login,
        "message": "Your card and all associated data have been removed.",
    }
