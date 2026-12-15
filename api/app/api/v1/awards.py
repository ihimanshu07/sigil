"""Awards endpoints."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import DbSession, RateLimited
from app.awards.catalogue import AWARDS, evaluate
from app.core.errors import ProfileNotFound
from app.models import UserAward
from app.schemas.card import AwardsOut
from app.services import scout
from app.services.validation import normalize_login

router = APIRouter(tags=["awards"])


@router.get(
    "/awards/{username}",
    response_model=AwardsOut,
    summary="Awards for a profile",
    description=(
        "Every award with its locked or unlocked state and progress toward the "
        "target. Awards already earned are never revoked, even if the "
        "underlying number later falls."
    ),
)
async def get_awards(session: DbSession, _: RateLimited, username: str) -> dict:
    login = normalize_login(username)
    profile = await scout.get_profile(session, login)
    snapshot = await scout.get_current_snapshot(session, profile.id) if profile else None
    if profile is None or snapshot is None:
        raise ProfileNotFound(f"@{login} has not been scouted yet.")

    context = await scout.award_context(session, profile)
    context["rating"] = snapshot.rating
    states = evaluate(snapshot.raw_metrics or {}, context)

    stored = {
        row.award_slug: row
        for row in (
            await session.execute(select(UserAward).where(UserAward.profile_id == profile.id))
        ).scalars()
    }

    awards = []
    for state in states:
        row = stored.get(state["slug"])
        # A stored unlock wins: awards are permanent once earned.
        unlocked = state["unlocked"] or bool(row and row.unlocked)
        awards.append(
            {
                **state,
                "unlocked": unlocked,
                "unlocked_at": row.unlocked_at if row else None,
            }
        )

    return {
        "login": profile.login,
        "unlocked_count": sum(1 for a in awards if a["unlocked"]),
        "total_count": len(AWARDS),
        "awards": awards,
    }


@router.get("/awards", summary="The full award catalogue")
async def list_award_catalogue(_: RateLimited) -> dict:
    return {
        "total": len(AWARDS),
        "awards": [
            {
                "slug": a.slug,
                "name": a.name,
                "description": a.description,
                "hint": a.hint,
                "icon": a.icon,
                "tier": a.tier,
                "category": a.category,
                "target": float(a.target) if a.target else 1.0,
            }
            for a in sorted(AWARDS, key=lambda x: x.sort_order)
        ],
    }
