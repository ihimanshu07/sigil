"""GitHub OAuth and signed session cookies.

Scope policy: ``read:user`` only, by default. The optional extra scope that
exposes private contribution *counts* is requested on a separate, explicit
consent step and is never bundled into the first login — which is why
``authorize_url`` takes ``include_private`` rather than reading it from config.

The OAuth access token is stored server-side and never leaves the API.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import GitHubUnavailable, Unauthorized
from app.core.logging import get_logger
from app.models import User

log = get_logger("sigil.auth")

SESSION_COOKIE = "sigil_session"
STATE_COOKIE = "sigil_oauth_state"
SESSION_MAX_AGE = 60 * 60 * 24 * 30  # 30 days

# Requested only when the user ticks the box. Private contribution counts come
# back through the same contributionsCollection field, aggregated; repository
# names and contents are never read.
PRIVATE_SCOPE = "repo"

_serializer = URLSafeTimedSerializer(settings.secret_key, salt="sigil-session")


def make_state() -> str:
    return secrets.token_urlsafe(24)


def authorize_url(state: str, *, include_private: bool = False) -> str:
    scopes = list(settings.oauth_scope_list)
    if include_private and PRIVATE_SCOPE not in scopes:
        scopes.append(PRIVATE_SCOPE)
    params = {
        "client_id": settings.github_oauth_client_id,
        "redirect_uri": settings.github_oauth_redirect_uri,
        "scope": " ".join(scopes),
        "state": state,
        "allow_signup": "true",
    }
    query = "&".join(f"{k}={httpx.QueryParams({k: v})[k]}" for k, v in params.items())
    return f"https://github.com/login/oauth/authorize?{query}"


async def exchange_code(code: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": settings.github_oauth_client_id,
                "client_secret": settings.github_oauth_client_secret,
                "code": code,
                "redirect_uri": settings.github_oauth_redirect_uri,
            },
            headers={"Accept": "application/json"},
        )
    if response.status_code >= 400:
        raise GitHubUnavailable("GitHub rejected the sign-in. Please try again.")
    payload = response.json()
    if payload.get("error") or not payload.get("access_token"):
        raise Unauthorized(
            "GitHub did not complete the sign-in. "
            f"({payload.get('error_description') or payload.get('error') or 'no token'})"
        )
    return payload


async def fetch_viewer(access_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{settings.github_rest_url}/user",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
            },
        )
    if response.status_code >= 400:
        raise Unauthorized("Could not read your GitHub profile.")
    return response.json()


async def upsert_user(
    session: AsyncSession, viewer: dict[str, Any], token_payload: dict[str, Any]
) -> User:
    github_id = int(viewer["id"])
    scopes = token_payload.get("scope") or settings.github_oauth_scopes
    include_private = PRIVATE_SCOPE in str(scopes)

    user = (
        await session.execute(select(User).where(User.github_id == github_id))
    ).scalar_one_or_none()

    if user is None:
        user = User(github_id=github_id, login=viewer["login"])
        session.add(user)

    user.login = viewer["login"]
    user.name = viewer.get("name")
    user.avatar_url = viewer.get("avatar_url")
    user.email = viewer.get("email")
    user.access_token = token_payload["access_token"]
    user.scopes = str(scopes)[:255]
    user.include_private = include_private
    user.last_login_at = datetime.now(UTC)
    user.deleted_at = None
    await session.flush()
    log.info("user_signed_in", login=user.login, private=include_private)
    return user


def issue_session(user: User) -> str:
    return _serializer.dumps({"uid": str(user.id), "login": user.login})


def read_session(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    try:
        return _serializer.loads(token, max_age=SESSION_MAX_AGE)
    except BadSignature:
        return None
    except Exception:
        return None


def cookie_kwargs() -> dict[str, Any]:
    """Cookie flags. Secure is off in development so localhost works over HTTP."""
    secure = settings.environment in ("production", "staging")
    return {
        "httponly": True,
        "secure": secure,
        "samesite": "lax",
        "max_age": SESSION_MAX_AGE,
        "path": "/",
    }


async def current_user(session: AsyncSession, token: str | None) -> User | None:
    data = read_session(token)
    if not data:
        return None
    import uuid as _uuid

    try:
        uid = _uuid.UUID(str(data.get("uid")))
    except (TypeError, ValueError):
        return None
    user = (
        await session.execute(select(User).where(User.id == uid, User.deleted_at.is_(None)))
    ).scalar_one_or_none()
    return user


def session_expiry() -> datetime:
    return datetime.now(UTC) + timedelta(seconds=SESSION_MAX_AGE)
