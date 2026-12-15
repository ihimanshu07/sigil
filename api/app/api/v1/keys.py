"""API key management for the public API."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Body

from app.api.deps import CurrentUser, DbSession, RateLimited
from app.core.config import settings
from app.core.errors import NotFound
from app.services import apikeys

router = APIRouter(tags=["api-keys"])


@router.get("/keys", summary="List your API keys")
async def list_keys(session: DbSession, user: CurrentUser, _: RateLimited) -> dict:
    keys = await apikeys.list_keys(session, user)
    return {
        "keys": [
            {
                "id": str(k.id),
                "name": k.name,
                "prefix": k.prefix,
                "rate_limit_per_hour": k.rate_limit_per_hour,
                "request_count": k.request_count,
                "last_used_at": k.last_used_at,
                "created_at": k.created_at,
                "is_active": k.is_active,
            }
            for k in keys
        ],
        "default_rate_limit_per_hour": settings.rate_limit_default_api_key_per_hour,
    }


@router.post(
    "/keys",
    status_code=201,
    summary="Create an API key",
    description=(
        "Returns the key once and never again — only a hash is stored. Send it "
        "as `X-API-Key` or `Authorization: Bearer`."
    ),
)
async def create_key(
    session: DbSession,
    user: CurrentUser,
    _: RateLimited,
    payload: Annotated[dict, Body(examples=[{"name": "my-readme-badge"}])],
) -> dict:
    key, plaintext = await apikeys.create_key(
        session, user, str(payload.get("name") or "Untitled key")
    )
    return {
        "id": str(key.id),
        "name": key.name,
        "prefix": key.prefix,
        "key": plaintext,
        "rate_limit_per_hour": key.rate_limit_per_hour,
        "warning": "Copy this key now. It will not be shown again.",
    }


@router.delete("/keys/{key_id}", summary="Revoke an API key")
async def revoke_key(
    session: DbSession, user: CurrentUser, _: RateLimited, key_id: uuid.UUID
) -> dict:
    if not await apikeys.revoke_key(session, user, key_id):
        raise NotFound("No such API key.")
    return {"revoked": True}
