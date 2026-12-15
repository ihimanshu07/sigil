"""Input validation for GitHub handles.

GitHub's own rule: 1-39 characters, alphanumerics and single hyphens, not
starting or ending with a hyphen. Validating before we call the API saves a
round trip and closes the obvious injection surface, since the handle is
interpolated into GraphQL variables and cache keys.
"""

from __future__ import annotations

import re

from app.core.errors import InvalidUsername

USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")

# Handles that are site routes rather than people.
RESERVED = frozenset(
    {
        "about",
        "admin",
        "api",
        "blog",
        "contact",
        "dashboard",
        "enterprise",
        "explore",
        "features",
        "help",
        "home",
        "login",
        "logout",
        "marketplace",
        "new",
        "notifications",
        "organizations",
        "pricing",
        "pulls",
        "search",
        "security",
        "settings",
        "signup",
        "site",
        "sponsors",
        "stars",
        "support",
        "topics",
        "trending",
        "watching",
    }
)


def normalize_login(value: str | None) -> str:
    """Validate and canonicalise a handle, or raise ``InvalidUsername``."""
    if not value:
        raise InvalidUsername("Enter a GitHub username.")

    candidate = value.strip().lstrip("@")
    # Accept a pasted profile URL as a convenience.
    if "github.com/" in candidate:
        candidate = candidate.split("github.com/", 1)[1]
    candidate = candidate.split("/", 1)[0].split("?", 1)[0].strip()

    if not candidate:
        raise InvalidUsername("Enter a GitHub username.")
    if len(candidate) > 39:
        raise InvalidUsername("GitHub usernames are at most 39 characters.")
    if not USERNAME_RE.match(candidate):
        raise InvalidUsername("GitHub usernames use letters, numbers and single hyphens only.")
    if candidate.lower() in RESERVED:
        raise InvalidUsername(f"'{candidate}' is a GitHub page, not a username.")
    return candidate
