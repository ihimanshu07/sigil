"""Head-to-head endpoints."""

from __future__ import annotations

import asyncio
import contextlib
import secrets
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Body, Query, Request, WebSocket, WebSocketDisconnect

from app.api.deps import DbSession, ScoutRateLimited
from app.api.presenters import card_dict
from app.core.config import settings
from app.core.errors import InvalidUsername
from app.core.logging import get_logger
from app.schemas.card import VersusOut
from app.services import league, liveroom, scout, versus
from app.services.themes import DEFAULT_THEME
from app.services.validation import normalize_login

log = get_logger("sigil.versus")

router = APIRouter(tags=["versus"])


async def _race(
    session: DbSession,
    request: Request,
    login_a: str,
    login_b: str,
    theme: str,
    *,
    mode: str = "static",
    room_code: str | None = None,
) -> dict:
    a = normalize_login(login_a)
    b = normalize_login(login_b)
    if a.lower() == b.lower():
        raise InvalidUsername("Pick two different profiles to race.")

    result_a = await scout.scout(
        session, a, ip=getattr(request.state, "client_ip", None), source="versus"
    )
    result_b = await scout.scout(
        session, b, ip=getattr(request.state, "client_ip", None), source="versus"
    )

    match, outcome = await versus.record_match(
        session,
        result_a.profile,
        result_b.profile,
        result_a.snapshot,
        result_b.snapshot,
        mode=mode,
        room_code=room_code,
    )

    # League points follow the race.
    season = await league.get_or_create_active_season(session)
    if outcome["winner"] is None:
        for profile in (result_a.profile, result_b.profile):
            await league.record_versus_result(
                session, profile, won=False, drawn=True, season=season
            )
    else:
        winner_is_a = outcome["winner"] == result_a.profile.login_lower
        await league.record_versus_result(session, result_a.profile, won=winner_is_a, season=season)
        await league.record_versus_result(
            session, result_b.profile, won=not winner_is_a, season=season
        )

    # Present in the order the caller asked for, flipping if storage reversed it.
    flipped = match.login_a != result_a.profile.login_lower
    sectors = [
        {**s, "a": s["b"], "b": s["a"], "winner": {"a": "b", "b": "a", "tie": "tie"}[s["winner"]]}
        if flipped
        else s
        for s in outcome["sectors"]
    ]
    sectors_a = outcome["sectors_b"] if flipped else outcome["sectors_a"]
    sectors_b = outcome["sectors_a"] if flipped else outcome["sectors_b"]

    winner_login = None
    if outcome["winner"]:
        winner_login = (
            result_a.profile.login
            if outcome["winner"] == result_a.profile.login_lower
            else result_b.profile.login
        )

    return {
        "a": card_dict(result_a.profile, result_a.snapshot, theme=theme, include_raw=False),
        "b": card_dict(result_b.profile, result_b.snapshot, theme=theme, include_raw=False),
        "sectors": sectors,
        "sectors_a": sectors_a,
        "sectors_b": sectors_b,
        "sectors_drawn": outcome["sectors_drawn"],
        "winner": winner_login,
        "decided_by": outcome["decided_by"],
        "clean_sweep": outcome["clean_sweep"],
        "margin": outcome["margin"],
        "match_id": str(match.id),
        "room_code": room_code,
        "share_url": (
            f"{settings.public_web_url}/versus/"
            f"{quote(result_a.profile.login)}/{quote(result_b.profile.login)}"
        ),
        "result_image_url": (
            f"{settings.public_web_url}/versus/"
            f"{quote(result_a.profile.login)}/{quote(result_b.profile.login)}/og.png"
        ),
    }


@router.get(
    "/versus/{login_a}/{login_b}",
    response_model=VersusOut,
    summary="Race two profiles",
    description=(
        "Compare two profiles across the six sectors. Both are scouted first, "
        "using cached snapshots where they are fresh."
    ),
)
async def get_versus(
    request: Request,
    session: DbSession,
    _: ScoutRateLimited,
    login_a: str,
    login_b: str,
    theme: Annotated[str, Query()] = DEFAULT_THEME,
) -> dict:
    return await _race(session, request, login_a, login_b, theme)


@router.post(
    "/versus",
    response_model=VersusOut,
    summary="Start a race",
    description=(
        "Same as the GET form, but accepts a body and can open a live room. "
        "Supply `live: true` to get a room code two signed-in users can watch "
        "the reveal through over WebSockets."
    ),
)
async def start_versus(
    request: Request,
    session: DbSession,
    _: ScoutRateLimited,
    payload: Annotated[
        dict, Body(examples=[{"a": "torvalds", "b": "sindresorhus", "live": False}])
    ],
    theme: Annotated[str, Query()] = DEFAULT_THEME,
) -> dict:
    live = bool(payload.get("live"))
    room_code = secrets.token_urlsafe(6)[:8].upper() if live else None
    result = await _race(
        session,
        request,
        str(payload.get("a") or ""),
        str(payload.get("b") or ""),
        theme,
        mode="live" if live else "static",
        room_code=room_code,
    )
    if room_code:
        # The outcome is decided here, once, and stored for the room — every
        # viewer then sees the same numbers however late they join.
        await liveroom.create_room(room_code, result)
    return result


@router.websocket("/versus/live/{room_code}")
async def versus_live(websocket: WebSocket, room_code: str) -> None:
    """Watch a race reveal in step with everybody else in the room.

    Protocol, all JSON:

    * server → ``{"type": "joined", "room", "viewers", "revealed", "total", "result"}``
    * client → ``{"type": "start"}`` begins (or resumes) the reveal
    * server → ``{"type": "sector", "revealed", "total"}`` once per sector
    * server → ``{"type": "finished" | "viewers" | "error", ...}``

    The result is decided before the socket opens, so nothing a client sends
    can change who wins.
    """
    code = room_code.strip().upper()[:12]
    await websocket.accept()

    room = await liveroom.get_room(code)
    if room is None:
        await websocket.send_json({"type": "error", "message": "That room has expired."})
        await websocket.close(code=4404)
        return

    total = len(room["payload"].get("sectors") or [])
    viewers = await liveroom.join(code)
    await liveroom.publish(code, {"type": "viewers", "viewers": viewers})
    await websocket.send_json(
        {
            "type": "joined",
            "room": code,
            "viewers": viewers,
            "revealed": room["revealed"],
            "total": total,
            "result": room["payload"],
        }
    )

    async def relay() -> None:
        async for message in liveroom.subscribe(code):
            await websocket.send_json(message)

    relay_task = asyncio.create_task(relay())
    reveal_task: asyncio.Task | None = None

    try:
        while True:
            message = await websocket.receive_json()
            if message.get("type") == "start" and total:
                # Only one connection drives the clock; the rest just watch.
                if await liveroom.claim_director(code):
                    reveal_task = asyncio.create_task(liveroom.run_reveal(code, total))
            elif message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # malformed frame, or the socket died mid-read
        log.info("live_socket_closed", room=code, error=str(exc))
    finally:
        relay_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await relay_task
        if reveal_task is not None:
            reveal_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await reveal_task
        remaining = await liveroom.leave(code)
        await liveroom.publish(code, {"type": "viewers", "viewers": remaining})
