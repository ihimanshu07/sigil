"""Model -> response-dict conversion, kept out of the route handlers."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from app.core.config import settings
from app.models import GitHubProfile, ScoreSnapshot
from app.scoring.registry import STAT_CODES
from app.services.themes import DEFAULT_THEME


def card_image_url(login: str, theme: str = DEFAULT_THEME, size: str = "card") -> str:
    query = f"?theme={quote(theme)}" + (f"&size={quote(size)}" if size != "card" else "")
    return f"{settings.public_web_url}/card/{quote(login)}.png{query}"


def badge_url(login: str, theme: str = DEFAULT_THEME) -> str:
    return f"{settings.public_web_url}/badge/{quote(login)}.svg?theme={quote(theme)}"


def share_url(login: str) -> str:
    return f"{settings.public_web_url}/{quote(login)}"


def profile_dict(profile: GitHubProfile) -> dict[str, Any]:
    return {
        "login": profile.login,
        "name": profile.name,
        "bio": profile.bio,
        "avatar_url": profile.avatar_url,
        "company": profile.company,
        "location": profile.location_raw,
        "country": profile.country,
        "country_name": profile.country_name,
        "organization": profile.organization,
        "top_language": profile.top_language,
        "followers": profile.followers,
        "following": profile.following,
        "public_repos": profile.public_repos,
        "player_number": profile.player_number,
        "github_created_at": profile.github_created_at,
        "github_url": f"https://github.com/{profile.login}",
    }


def card_dict(
    profile: GitHubProfile,
    snapshot: ScoreSnapshot,
    *,
    theme: str = DEFAULT_THEME,
    from_cache: bool = False,
    refreshing: bool = False,
    population_percentiles: dict[str, Any] | None = None,
    record: dict[str, int] | None = None,
    rank: dict[str, int] | None = None,
    include_raw: bool = True,
) -> dict[str, Any]:
    """The full card payload. ``include_raw`` is off for list endpoints, where
    the sub-metric detail would dominate the response size."""
    from app.scoring.tiers import tier_for

    tier = tier_for(snapshot.rating)
    return {
        "profile": profile_dict(profile),
        "rating": snapshot.rating,
        "tier": snapshot.tier,
        "tier_stars": snapshot.tier_stars,
        "tier_blurb": tier.blurb,
        "archetype": snapshot.archetype,
        "archetype_slug": snapshot.archetype_slug,
        "archetype_blurb": _archetype_blurb(snapshot.archetype_slug),
        "stats": snapshot.stats,
        "stat_details": snapshot.stat_details if include_raw else {},
        "percentiles": snapshot.percentiles,
        "population_percentiles": population_percentiles or {},
        "penalties": snapshot.penalties,
        "languages": snapshot.languages,
        "weights": snapshot.weights,
        "raw_metrics": snapshot.raw_metrics if include_raw else {},
        "record": record or {},
        "rank": rank or {},
        "engine_version": snapshot.engine_version,
        "computed_at": snapshot.computed_at,
        "from_cache": from_cache,
        "refreshing": refreshing,
        "card_image_url": card_image_url(profile.login, theme),
        "badge_url": badge_url(profile.login, theme),
        "share_url": share_url(profile.login),
    }


def _archetype_blurb(slug: str) -> str:
    from app.scoring.archetypes import ARCHETYPES

    for archetype in ARCHETYPES:
        if archetype.slug == slug:
            return archetype.blurb
    return ""


def history_dict(login: str, snapshots: list[ScoreSnapshot], weeks: int) -> dict[str, Any]:
    points = [
        {
            "computed_at": s.computed_at,
            "iso_year": s.iso_year,
            "iso_week": s.iso_week,
            "rating": s.rating,
            "stats": s.stats,
        }
        for s in snapshots
    ]
    rating_change = (points[-1]["rating"] - points[0]["rating"]) if len(points) > 1 else 0
    stat_changes = (
        {
            code: points[-1]["stats"].get(code, 0) - points[0]["stats"].get(code, 0)
            for code in STAT_CODES
        }
        if len(points) > 1
        else dict.fromkeys(STAT_CODES, 0)
    )
    return {
        "login": login,
        "weeks": weeks,
        "points": points,
        "rating_change": rating_change,
        "stat_changes": stat_changes,
    }
