"""FastAPI dependencies: sessions, the current user, API keys, rate limits."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import get_session
from app.core.errors import Unauthorized
from app.models import ApiKey, User
from app.services import apikeys, auth, ratelimit


async def db_session() -> AsyncIterator[AsyncSession]:
    async for session in get_session():
        yield session


DbSession = Annotated[AsyncSession, Depends(db_session)]


def client_ip(request: Request) -> str:
    """Caller address, honouring one layer of trusted proxy.

    Fly.io and Railway both terminate TLS in front of the app, so the first
    entry of X-Forwarded-For is the real client. Anything further left is
    attacker-controlled and ignored.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    return request.client.host if request.client else "unknown"


ClientIp = Annotated[str, Depends(client_ip)]


async def optional_api_key(
    session: DbSession,
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header()] = None,
) -> ApiKey | None:
    raw = x_api_key
    if not raw and authorization and authorization.lower().startswith("bearer "):
        raw = authorization.split(" ", 1)[1].strip()
    if not raw:
        return None
    return await apikeys.resolve_key(session, raw)


OptionalApiKey = Annotated[ApiKey | None, Depends(optional_api_key)]


async def rate_limited(request: Request, ip: ClientIp, key: OptionalApiKey) -> None:
    """General budget: per key when one is supplied, per IP otherwise."""
    if key is not None:
        status = await ratelimit.enforce_api_key(str(key.id), key.rate_limit_per_hour)
    else:
        status = await ratelimit.enforce_general(ip)
    request.state.rate_limit_headers = status.headers()


RateLimited = Annotated[None, Depends(rate_limited)]


async def scout_rate_limited(request: Request, ip: ClientIp, key: OptionalApiKey) -> None:
    """Tighter budget for calls that can spend GitHub quota."""
    if key is not None:
        status = await ratelimit.enforce_api_key(str(key.id), key.rate_limit_per_hour)
    else:
        status = await ratelimit.enforce_scout(ip)
    request.state.rate_limit_headers = status.headers()


ScoutRateLimited = Annotated[None, Depends(scout_rate_limited)]


async def optional_user(request: Request, session: DbSession) -> User | None:
    return await auth.current_user(session, request.cookies.get(auth.SESSION_COOKIE))


OptionalUser = Annotated[User | None, Depends(optional_user)]


async def required_user(user: OptionalUser) -> User:
    if user is None:
        raise Unauthorized()
    return user


CurrentUser = Annotated[User, Depends(required_user)]


def oauth_required() -> None:
    if not settings.oauth_configured:
        raise Unauthorized(
            "Sign-in is not configured on this deployment. Set "
            "GITHUB_OAUTH_CLIENT_ID and GITHUB_OAUTH_CLIENT_SECRET."
        )
