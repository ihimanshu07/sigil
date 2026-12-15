"""Embeddable artefacts.

The badge is generated here rather than in the renderer because it is pure SVG
with no layout engine behind it, and READMEs need it to be fast and cacheable
above all. The full card PNG is rendered by the web app with Satori, where the
font and layout stack lives.

Caching: ``public, max-age=1h, stale-while-revalidate=24h``. A CDN therefore
serves a slightly stale badge instantly and refreshes behind the scenes, which
is the right trade for a README image.
"""

from __future__ import annotations

from typing import Annotated
from xml.sax.saxutils import escape

from fastapi import APIRouter, Query, Response

from app.api.deps import DbSession
from app.core.config import settings
from app.scoring.tiers import MAX_STARS, tier_for
from app.services import scout
from app.services.themes import DEFAULT_THEME, get_theme
from app.services.validation import normalize_login

router = APIRouter(tags=["embeds"])

# Approximate advance width per character for the condensed display face, as a
# fraction of font size. Good enough to size a chip without shipping metrics.
_CHAR_WIDTH = 0.56


def _cache_headers(found: bool) -> dict[str, str]:
    if not found:
        # Do not let a 'not scouted yet' badge stick around for an hour.
        return {"Cache-Control": "public, max-age=60"}
    return {
        "Cache-Control": (
            f"public, max-age={settings.card_cache_max_age}, "
            f"stale-while-revalidate={settings.card_stale_while_revalidate}"
        ),
        "Vary": "Accept-Encoding",
    }


def _text_width(text: str, size: float) -> float:
    return len(text) * size * _CHAR_WIDTH


def _star_path(cx: float, cy: float, r: float) -> str:
    """A five-pointed star, drawn from scratch so no icon font is needed."""
    import math

    points = []
    for i in range(10):
        radius = r if i % 2 == 0 else r * 0.42
        angle = -math.pi / 2 + i * math.pi / 5
        points.append(f"{cx + radius * math.cos(angle):.2f},{cy + radius * math.sin(angle):.2f}")
    return " ".join(points)


def _render_badge(
    *,
    label: str,
    rating: int | None,
    tier_name: str,
    stars: int,
    theme_slug: str,
    style: str,
    message: str | None = None,
) -> str:
    theme = get_theme(theme_slug)
    palette = theme.config.get("palette", {})
    fonts = theme.config.get("fonts", {})

    bg = palette.get("bg", "#1a0f2e")
    panel = palette.get("panel", "#241640")
    accent = palette.get("accent", "#ff3d8b")
    warm = palette.get("accentWarm", "#ff9a3c")
    text_colour = palette.get("text", "#ffe9f3")
    star_on = palette.get("starOn", "#ffd166")
    star_off = palette.get("starOff", "#5a3a78")
    display = fonts.get("display", "Oswald")
    font_stack = f"{display},'Arial Narrow',Arial,sans-serif"

    height = 20 if style == "flat" else 28
    label_size = 11 if style == "flat" else 12
    value_size = 13 if style == "flat" else 17
    pad = 8

    value_text = message if rating is None else str(rating)
    label_w = _text_width(label.upper(), label_size) + pad * 2
    value_w = _text_width(value_text, value_size) + pad * 2
    star_w = 0.0
    if rating is not None and style != "flat":
        star_w = MAX_STARS * 11 + pad
        value_w = _text_width(value_text, value_size) + pad * 1.5
    total_w = label_w + value_w + star_w

    radius = 4 if style == "flat" else height / 2
    accessible = (
        f"{label} rating {rating} out of 99, {tier_name} tier"
        if rating is not None
        else f"{label}: {value_text}"
    )

    stars_svg = ""
    if star_w:
        for index in range(MAX_STARS):
            cx = label_w + value_w + 6 + index * 11
            colour = star_on if index < stars else star_off
            stars_svg += f'<polygon points="{_star_path(cx, height / 2, 4.6)}" fill="{colour}"/>'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w:.0f}" height="{height}" \
viewBox="0 0 {total_w:.0f} {height}" role="img" aria-label="{escape(accessible)}">
  <title>{escape(accessible)}</title>
  <defs>
    <linearGradient id="sigil-value" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="100%" stop-color="{warm}"/>
    </linearGradient>
    <clipPath id="sigil-clip">
      <rect width="{total_w:.0f}" height="{height}" rx="{radius}"/>
    </clipPath>
  </defs>
  <g clip-path="url(#sigil-clip)">
    <rect width="{total_w:.0f}" height="{height}" fill="{bg}"/>
    <rect width="{label_w:.0f}" height="{height}" fill="{panel}"/>
    <rect x="{label_w:.0f}" width="{value_w:.0f}" height="{height}" fill="url(#sigil-value)"/>
    {stars_svg}
  </g>
  <rect width="{total_w:.0f}" height="{height}" rx="{radius}" fill="none" \
stroke="{accent}" stroke-opacity="0.55" stroke-width="1"/>
  <g font-family="{font_stack}" font-weight="700" text-anchor="middle">
    <text x="{label_w / 2:.0f}" y="{height / 2 + label_size / 3:.0f}" \
font-size="{label_size}" fill="{text_colour}" letter-spacing="1.1">{escape(label.upper())}</text>
    <text x="{label_w + value_w / 2:.0f}" y="{height / 2 + value_size / 3:.0f}" \
font-size="{value_size}" fill="{bg}">{escape(value_text)}</text>
  </g>
</svg>"""


@router.get(
    "/badge/{username}.svg",
    summary="Rating badge for a README",
    response_class=Response,
    responses={200: {"content": {"image/svg+xml": {}}}},
    description=(
        "A small SVG chip showing the rating and tier stars. Cached for an hour "
        "with a 24-hour stale-while-revalidate window, so a README never waits "
        "on a cold render."
    ),
)
async def badge(
    session: DbSession,
    username: str,
    theme: Annotated[str, Query()] = DEFAULT_THEME,
    style: Annotated[str, Query(pattern="^(flat|stars)$")] = "stars",
    label: Annotated[str, Query(max_length=16)] = "SIGIL",
) -> Response:
    try:
        login = normalize_login(username)
    except Exception:
        svg = _render_badge(
            label=label,
            rating=None,
            tier_name="",
            stars=0,
            theme_slug=theme,
            style=style,
            message="invalid",
        )
        return Response(svg, media_type="image/svg+xml", headers=_cache_headers(False))

    profile = await scout.get_profile(session, login)
    snapshot = await scout.get_current_snapshot(session, profile.id) if profile else None

    if snapshot is None:
        svg = _render_badge(
            label=label,
            rating=None,
            tier_name="",
            stars=0,
            theme_slug=theme,
            style=style,
            message="not rated",
        )
        return Response(svg, media_type="image/svg+xml", headers=_cache_headers(False))

    tier = tier_for(snapshot.rating)
    svg = _render_badge(
        label=label,
        rating=snapshot.rating,
        tier_name=tier.name,
        stars=snapshot.tier_stars,
        theme_slug=theme,
        style=style,
    )
    headers = _cache_headers(True)
    headers["ETag"] = f'W/"{snapshot.id}-{theme}-{style}"'
    return Response(svg, media_type="image/svg+xml", headers=headers)
