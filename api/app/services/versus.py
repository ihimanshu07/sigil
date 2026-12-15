"""Head-to-head races.

Six sectors, one per stat, revealed in registry order. The overall winner is
whoever takes the most sectors; sectors tied, the higher rating wins; both
tied, it is a draw. Rating is the tie-break rather than the primary measure so
a race can be lost by the higher-rated profile, which is what makes it worth
watching.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models import GitHubProfile, Match, ScoreSnapshot
from app.scoring.registry import STAT_CODES, STATS_BY_CODE

log = get_logger("sigil.versus")

SECTOR_COUNT = len(STAT_CODES)


def build_sectors(snapshot_a: ScoreSnapshot, snapshot_b: ScoreSnapshot) -> list[dict[str, Any]]:
    """One entry per stat, in the order the reveal animation plays."""
    sectors: list[dict[str, Any]] = []
    for index, code in enumerate(STAT_CODES, start=1):
        value_a = int(getattr(snapshot_a, code.lower()))
        value_b = int(getattr(snapshot_b, code.lower()))
        if value_a > value_b:
            winner = "a"
        elif value_b > value_a:
            winner = "b"
        else:
            winner = "tie"
        stat = STATS_BY_CODE[code]
        sectors.append(
            {
                "sector": index,
                "stat": code,
                "name": stat.name,
                "tagline": stat.tagline,
                "a": value_a,
                "b": value_b,
                "winner": winner,
                "delta": abs(value_a - value_b),
            }
        )
    return sectors


def summarise(
    snapshot_a: ScoreSnapshot,
    snapshot_b: ScoreSnapshot,
    login_a: str,
    login_b: str,
) -> dict[str, Any]:
    """Full race result, with no database involvement — pure and testable."""
    sectors = build_sectors(snapshot_a, snapshot_b)
    sectors_a = sum(1 for s in sectors if s["winner"] == "a")
    sectors_b = sum(1 for s in sectors if s["winner"] == "b")

    if sectors_a > sectors_b:
        winner, reason = login_a, "sectors"
    elif sectors_b > sectors_a:
        winner, reason = login_b, "sectors"
    elif snapshot_a.rating > snapshot_b.rating:
        winner, reason = login_a, "rating"
    elif snapshot_b.rating > snapshot_a.rating:
        winner, reason = login_b, "rating"
    else:
        winner, reason = None, "draw"

    return {
        "sectors": sectors,
        "sectors_a": sectors_a,
        "sectors_b": sectors_b,
        "sectors_drawn": SECTOR_COUNT - sectors_a - sectors_b,
        "winner": winner,
        "decided_by": reason,
        "clean_sweep": sectors_a == SECTOR_COUNT or sectors_b == SECTOR_COUNT,
        "rating_a": snapshot_a.rating,
        "rating_b": snapshot_b.rating,
        "margin": abs(snapshot_a.rating - snapshot_b.rating),
    }


async def record_match(
    session: AsyncSession,
    profile_a: GitHubProfile,
    profile_b: GitHubProfile,
    snapshot_a: ScoreSnapshot,
    snapshot_b: ScoreSnapshot,
    *,
    mode: str = "static",
    room_code: str | None = None,
) -> tuple[Match, dict[str, Any]]:
    """Store a race, or return the existing row for the same two snapshots.

    Logins are stored in lexical order so ``/versus/a/b`` and ``/versus/b/a``
    resolve to one row; the caller flips the presentation, not the data.
    """
    first, second = profile_a, profile_b
    first_snap, second_snap = snapshot_a, snapshot_b
    if profile_a.login_lower > profile_b.login_lower:
        first, second = profile_b, profile_a
        first_snap, second_snap = snapshot_b, snapshot_a

    existing = (
        await session.execute(
            select(Match).where(
                Match.login_a == first.login_lower,
                Match.login_b == second.login_lower,
                Match.snapshot_a_id == first_snap.id,
                Match.snapshot_b_id == second_snap.id,
            )
        )
    ).scalar_one_or_none()

    result = summarise(first_snap, second_snap, first.login_lower, second.login_lower)

    if existing is not None:
        return existing, result

    match = Match(
        login_a=first.login_lower,
        login_b=second.login_lower,
        display_a=first.login,
        display_b=second.login,
        snapshot_a_id=first_snap.id,
        snapshot_b_id=second_snap.id,
        rating_a=first_snap.rating,
        rating_b=second_snap.rating,
        sectors_a=result["sectors_a"],
        sectors_b=result["sectors_b"],
        winner=result["winner"],
        margin=result["margin"],
        sectors=result["sectors"],
        mode=mode,
        room_code=room_code,
        finished_at=datetime.now(UTC),
    )
    session.add(match)
    await session.flush()
    log.info(
        "match_recorded",
        a=first.login_lower,
        b=second.login_lower,
        winner=result["winner"],
        sectors=f"{result['sectors_a']}-{result['sectors_b']}",
    )
    return match, result


async def match_record(session: AsyncSession, login_lower: str) -> dict[str, int]:
    """A profile's win/loss/draw tally, shown on the card and in the garage."""
    rows = (
        await session.execute(
            select(Match.winner, func.count(Match.id))
            .where(or_(Match.login_a == login_lower, Match.login_b == login_lower))
            .group_by(Match.winner)
        )
    ).all()

    wins = losses = draws = 0
    for winner, count in rows:
        if winner is None:
            draws += int(count)
        elif winner == login_lower:
            wins += int(count)
        else:
            losses += int(count)
    return {"wins": wins, "losses": losses, "draws": draws, "played": wins + losses + draws}


async def recent_matches(
    session: AsyncSession, login_lower: str, *, limit: int = 10
) -> list[Match]:
    rows = (
        (
            await session.execute(
                select(Match)
                .where(or_(Match.login_a == login_lower, Match.login_b == login_lower))
                .order_by(Match.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)
