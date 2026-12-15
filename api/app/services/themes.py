"""Theme ("livery") loading and unlock rules.

A theme is a JSON file in ``app/themes/``. Adding one means dropping a file in
that directory — no code change, which is the requirement. The renderer reads
only from the palette, fonts, labels, texture and portrait sections, so a new
theme can restyle the whole card without touching Python or TypeScript.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.logging import get_logger

log = get_logger("sigil.themes")

THEMES_DIR = Path(__file__).resolve().parent.parent / "themes"
DEFAULT_THEME = "neon-sunset"


@dataclass(frozen=True, slots=True)
class Theme:
    slug: str
    name: str
    description: str
    order: int
    unlock: dict[str, Any]
    config: dict[str, Any]

    def as_dict(self, *, unlocked: bool = True, progress: float | None = None) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "description": self.description,
            "order": self.order,
            "unlock": self.unlock,
            "unlocked": unlocked,
            "progress": progress,
            "palette": self.config.get("palette", {}),
            "gradients": self.config.get("gradients", {}),
            "fonts": self.config.get("fonts", {}),
            "labels": self.config.get("labels", {}),
            "texture": self.config.get("texture", {}),
            "portrait": self.config.get("portrait", {}),
            "card": self.config.get("card", {}),
        }


@lru_cache(maxsize=1)
def load_themes() -> dict[str, Theme]:
    """Every theme on disk, keyed by slug. Parsed once per process."""
    themes: dict[str, Theme] = {}
    if not THEMES_DIR.is_dir():
        log.error("themes_dir_missing", path=str(THEMES_DIR))
        return themes

    for path in sorted(THEMES_DIR.glob("*.json")):
        try:
            with path.open(encoding="utf-8") as fh:
                config = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            log.error("theme_load_failed", path=path.name, error=str(exc))
            continue

        slug = config.get("slug") or path.stem
        themes[slug] = Theme(
            slug=slug,
            name=config.get("name", slug.title()),
            description=config.get("description", ""),
            order=int(config.get("order", 99)),
            unlock=config.get("unlock", {"type": "default", "label": "Unlocked"}),
            config=config,
        )

    if DEFAULT_THEME not in themes:
        log.error("default_theme_missing", expected=DEFAULT_THEME)
    return dict(sorted(themes.items(), key=lambda kv: kv[1].order))


def get_theme(slug: str | None) -> Theme:
    """Resolve a slug, falling back to the default rather than erroring.

    A card must always render: an unknown or retired theme slug in a cached URL
    should degrade to Neon Sunset, not 404.
    """
    themes = load_themes()
    if slug and slug in themes:
        return themes[slug]
    return themes[DEFAULT_THEME]


def unlock_state(theme: Theme, *, rating: int = 0, versus_wins: int = 0) -> tuple[bool, float]:
    """``(unlocked, progress)`` for one theme against a profile's achievements.

    ``progress`` is 0..1 and drives the progress bar on a locked livery.
    """
    rule = theme.unlock or {}
    kind = rule.get("type", "default")

    if kind == "default":
        return True, 1.0
    if kind == "rating":
        threshold = float(rule.get("threshold", 0) or 0)
        if threshold <= 0:
            return True, 1.0
        return rating >= threshold, min(1.0, rating / threshold)
    if kind == "versus_wins":
        threshold = float(rule.get("threshold", 0) or 0)
        if threshold <= 0:
            return True, 1.0
        return versus_wins >= threshold, min(1.0, versus_wins / threshold)

    log.warning("theme_unknown_unlock_rule", theme=theme.slug, rule=kind)
    return True, 1.0


def list_themes(*, rating: int = 0, versus_wins: int = 0) -> list[dict[str, Any]]:
    """Every theme with its unlock state for a given profile."""
    out = []
    for theme in load_themes().values():
        unlocked, progress = unlock_state(theme, rating=rating, versus_wins=versus_wins)
        out.append(theme.as_dict(unlocked=unlocked, progress=round(progress, 3)))
    return out
