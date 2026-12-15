"""The garage: a signed-in user's saved cards and rivals."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, RateLimited
from app.api.presenters import card_image_url
from app.core.errors import NotFound
from app.models import GarageItem
from app.schemas.card import GarageOut
from app.services import scout
from app.services.themes import DEFAULT_THEME
from app.services.validation import normalize_login

router = APIRouter(tags=["garage"])


async def _item_dict(session: DbSession, item: GarageItem) -> dict:
    profile = await scout.get_profile(session, item.login_lower)
    snapshot = await scout.get_current_snapshot(session, profile.id) if profile else None
    rating_now = snapshot.rating if snapshot else None
    return {
        "id": str(item.id),
        "login": item.display_login,
        "kind": item.kind,
        "theme": item.theme,
        "note": item.note,
        "rating_at_save": item.rating_at_save,
        "rating_now": rating_now,
        "rating_change": (
            rating_now - item.rating_at_save
            if rating_now is not None and item.rating_at_save is not None
            else None
        ),
        "tier": snapshot.tier if snapshot else None,
        "avatar_url": profile.avatar_url if profile else None,
        "saved_at": item.created_at,
        "card_image_url": card_image_url(item.display_login, item.theme),
    }


@router.get(
    "/garage",
    response_model=GarageOut,
    summary="List saved cards and rivals",
)
async def list_garage(session: DbSession, user: CurrentUser, _: RateLimited) -> dict:
    rows = (
        (
            await session.execute(
                select(GarageItem)
                .where(GarageItem.user_id == user.id)
                .order_by(GarageItem.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    cards, rivals = [], []
    for row in rows:
        payload = await _item_dict(session, row)
        (rivals if row.kind == "rival" else cards).append(payload)
    return {"cards": cards, "rivals": rivals}


@router.post(
    "/garage",
    summary="Save a card or rival",
    description=(
        "Add a profile to the garage. `kind` is `card` (a card you collected) "
        "or `rival` (somebody you race). Saving the same profile twice updates "
        "the existing entry rather than duplicating it."
    ),
)
async def add_to_garage(
    session: DbSession,
    user: CurrentUser,
    _: RateLimited,
    payload: Annotated[
        dict, Body(examples=[{"login": "torvalds", "kind": "rival", "theme": "neon-sunset"}])
    ],
) -> dict:
    login = normalize_login(str(payload.get("login") or ""))
    kind = "rival" if str(payload.get("kind")) == "rival" else "card"
    theme = str(payload.get("theme") or DEFAULT_THEME)

    result = await scout.scout(session, login, source="garage")

    existing = (
        await session.execute(
            select(GarageItem).where(
                GarageItem.user_id == user.id,
                GarageItem.login_lower == login.lower(),
                GarageItem.kind == kind,
            )
        )
    ).scalar_one_or_none()

    if existing is not None:
        existing.theme = theme
        existing.note = payload.get("note") or existing.note
        existing.rating_at_save = result.snapshot.rating
        existing.last_refreshed_at = result.snapshot.computed_at
        await session.flush()
        return {"saved": True, "created": False, "item": await _item_dict(session, existing)}

    item = GarageItem(
        user_id=user.id,
        profile_id=result.profile.id,
        login_lower=login.lower(),
        display_login=result.profile.login,
        kind=kind,
        theme=theme,
        note=payload.get("note"),
        rating_at_save=result.snapshot.rating,
        last_refreshed_at=result.snapshot.computed_at,
    )
    session.add(item)
    await session.flush()
    return {"saved": True, "created": True, "item": await _item_dict(session, item)}


@router.post(
    "/garage/{item_id}/refresh",
    summary="Re-scout a saved profile",
)
async def refresh_item(
    session: DbSession, user: CurrentUser, _: RateLimited, item_id: uuid.UUID
) -> dict:
    item = (
        await session.execute(
            select(GarageItem).where(GarageItem.id == item_id, GarageItem.user_id == user.id)
        )
    ).scalar_one_or_none()
    if item is None:
        raise NotFound("That garage entry does not exist.")

    result = await scout.scout(session, item.display_login, force=True, source="garage")
    item.last_refreshed_at = result.snapshot.computed_at
    await session.flush()
    return {"refreshed": True, "item": await _item_dict(session, item)}


@router.delete(
    "/garage",
    summary="Remove a saved card or rival",
    description="Delete by `id`, or by `login` plus `kind`.",
)
async def remove_from_garage(
    session: DbSession,
    user: CurrentUser,
    _: RateLimited,
    id: Annotated[uuid.UUID | None, Query()] = None,
    login: Annotated[str | None, Query()] = None,
    kind: Annotated[str, Query()] = "card",
) -> dict:
    query = select(GarageItem).where(GarageItem.user_id == user.id)
    if id is not None:
        query = query.where(GarageItem.id == id)
    elif login:
        query = query.where(
            GarageItem.login_lower == normalize_login(login).lower(),
            GarageItem.kind == kind,
        )
    else:
        raise NotFound("Supply either an id or a login to remove.")

    item = (await session.execute(query)).scalar_one_or_none()
    if item is None:
        raise NotFound("That garage entry does not exist.")

    await session.delete(item)
    return {"removed": True}
