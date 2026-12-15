"""GitHub OAuth routes.

The flow is deliberately explicit about scope. ``/auth/github`` asks for
``read:user`` only. A user who wants private contribution counts folded into
their rating must come through ``/auth/github?include_private=true``, which the
frontend only ever calls from a settings screen that explains what the extra
scope grants.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import CurrentUser, DbSession, OptionalUser, RateLimited, oauth_required
from app.core.config import settings
from app.core.errors import Unauthorized
from app.core.logging import get_logger
from app.services import auth

router = APIRouter(tags=["auth"])
log = get_logger("sigil.auth.routes")


@router.get(
    "/auth/github",
    dependencies=[Depends(oauth_required)],
    summary="Begin GitHub sign-in",
    description=(
        "Redirects to GitHub. Requests `read:user` only. Set "
        "`include_private=true` to additionally request the scope that exposes "
        "private contribution counts — only call this from a screen that has "
        "explained what it grants."
    ),
)
async def begin_oauth(
    _: RateLimited,
    include_private: Annotated[bool, Query()] = False,
    next: Annotated[str, Query(description="Relative path to return to.")] = "/garage",
) -> Response:
    state = auth.make_state()
    response = RedirectResponse(
        auth.authorize_url(state, include_private=include_private), status_code=307
    )
    # Only a relative path is honoured, so this cannot become an open redirect.
    safe_next = next if next.startswith("/") and not next.startswith("//") else "/garage"
    response.set_cookie(
        auth.STATE_COOKIE,
        f"{state}|{safe_next}",
        max_age=600,
        httponly=True,
        secure=settings.environment in ("production", "staging"),
        samesite="lax",
        path="/",
    )
    return response


@router.get(
    "/auth/github/callback",
    dependencies=[Depends(oauth_required)],
    summary="GitHub sign-in callback",
)
async def oauth_callback(
    request: Request,
    session: DbSession,
    code: Annotated[str, Query()],
    state: Annotated[str, Query()],
) -> Response:
    cookie = request.cookies.get(auth.STATE_COOKIE) or ""
    expected, _, next_path = cookie.partition("|")
    if not expected or state != expected:
        raise Unauthorized("Sign-in could not be verified. Please try again.")

    token_payload = await auth.exchange_code(code)
    viewer = await auth.fetch_viewer(token_payload["access_token"])
    user = await auth.upsert_user(session, viewer, token_payload)
    await session.commit()

    destination = next_path if next_path.startswith("/") else "/garage"
    response = RedirectResponse(f"{settings.public_web_url}{destination}", status_code=307)
    response.set_cookie(auth.SESSION_COOKIE, auth.issue_session(user), **auth.cookie_kwargs())
    response.delete_cookie(auth.STATE_COOKIE, path="/")
    return response


@router.get("/auth/me", summary="The signed-in user")
async def read_me(user: OptionalUser) -> dict:
    if user is None:
        return {"authenticated": False, "user": None}
    return {
        "authenticated": True,
        "user": {
            "login": user.login,
            "name": user.name,
            "avatar_url": user.avatar_url,
            "include_private": user.include_private,
            "scopes": user.scopes,
        },
    }


@router.post("/auth/logout", summary="Sign out")
async def logout() -> Response:
    from fastapi.responses import JSONResponse

    response = JSONResponse({"signed_out": True})
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return response


@router.delete(
    "/auth/me",
    summary="Delete your account and all data",
    description=(
        "Removes your Sigil account, your garage, your API keys, your card and "
        "every snapshot. Irreversible, and takes effect immediately."
    ),
)
async def delete_account(session: DbSession, user: CurrentUser) -> Response:
    from fastapi.responses import JSONResponse

    from app.services import scout as scout_service

    profile = await scout_service.get_profile(session, user.login)
    if profile is not None:
        await session.delete(profile)
    await session.delete(user)
    await session.commit()

    log.info("account_deleted", login=user.login)
    response = JSONResponse(
        {
            "deleted": True,
            "message": "Your account and all associated data have been removed.",
        }
    )
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return response
