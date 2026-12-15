#!/usr/bin/env python
"""Seed the database.

Two modes:

* **scout** (default) — scouts twenty well-known public profiles through the
  real GitHub API, which is what you want before a demo or a screenshot. Needs
  ``GITHUB_TOKEN`` in the environment or ``.env``: GitHub's GraphQL API rejects
  unauthenticated requests outright, even for public data.

* **demo** (``--demo``) — generates synthetic profiles across the whole rating
  range without touching GitHub. Useful for working on the interface, for
  rendering tests, and in CI.

Usage:
    python scripts/seed.py                 # scout the 20 sample profiles
    python scripts/seed.py --demo          # 20 synthetic profiles, no network
    python scripts/seed.py --only torvalds # scout one profile
"""

from __future__ import annotations

import argparse
import asyncio
import os
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_DIR = ROOT / "api"
sys.path.insert(0, str(API_DIR))

# Twenty public profiles spanning very different shapes: kernel maintainers,
# prolific package authors, framework leads, reviewers and educators. The
# spread matters more than the fame — it gives the percentile population
# something to be a population of.
SAMPLE_PROFILES = [
    "torvalds",
    "sindresorhus",
    "yyx990803",
    "gaearon",
    "tj",
    "kentcdodds",
    "addyosmani",
    "mitsuhiko",
    "bradfitz",
    "antfu",
    "jlord",
    "rich-harris",
    "tiangolo",
    "charliermarsh",
    "jaraco",
    "willmcgugan",
    "simonw",
    "mrdoob",
    "paulirish",
    "hadley",
]


def load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        # Tolerate "KEY=value  # note", even though .env.example avoids it.
        if "#" in value and not value.startswith(('"', "'")):
            value = value.split("#", 1)[0].strip()
        os.environ.setdefault(key.strip(), value.strip("\"'"))


def in_container() -> bool:
    """True when this process is already inside the Compose network."""
    return Path("/.dockerenv").exists() or os.environ.get("SIGIL_IN_CONTAINER") == "1"


def configure_for_host() -> None:
    """Point at the Compose services as published on the host.

    Only when running *outside* the stack. `docker compose exec api python
    /srv/scripts/seed.py` is already on the Compose network, where `db` and
    `redis` resolve and the published host ports do not exist.
    """
    if in_container():
        return

    # An explicit DATABASE_URL means this is pointed at a real deployment --
    # CI, or a managed database like Neon -- not at the local Compose stack.
    # Rewriting it to localhost there is how you silently seed nothing.
    if os.environ.get("DATABASE_URL"):
        return

    db_port = os.environ.get("DB_HOST_PORT", "5432")
    user = os.environ.get("POSTGRES_USER", "sigil")
    password = os.environ.get("POSTGRES_PASSWORD", "sigil")
    database = os.environ.get("POSTGRES_DB", "sigil")
    if os.environ.get("POSTGRES_HOST", "db") == "db":
        os.environ["DATABASE_URL"] = (
            f"postgresql+psycopg://{user}:{password}@localhost:{db_port}/{database}"
        )
    os.environ["REDIS_HOST"] = "localhost"
    os.environ["REDIS_PORT"] = os.environ.get("REDIS_HOST_PORT", "6379")


async def seed_scout(logins: list[str], *, force: bool) -> int:
    from app.core.db import dispose_engine, get_sessionmaker
    from app.core.errors import SigilError
    from app.github.client import GitHubClient, rate_limit_state
    from app.services import league, scout

    if not os.environ.get("GITHUB_TOKEN"):
        print(
            "GITHUB_TOKEN is not set. GitHub's GraphQL API requires a token even "
            "for public data.\nCreate one at https://github.com/settings/tokens "
            "(no scopes needed for public data),\nput it in .env, and run this "
            "again — or use --demo for synthetic data.",
            file=sys.stderr,
        )
        return 2

    client = GitHubClient()
    sessionmaker = get_sessionmaker()
    failures = 0

    try:
        for index, login in enumerate(logins, start=1):
            async with sessionmaker() as session:
                try:
                    result = await scout.scout(
                        session, login, force=force, client=client,
                        trigger="seed", source="seed",
                    )
                    await league.record_rating_progress(
                        session, result.profile, result.snapshot
                    )
                    await session.commit()
                    snapshot = result.snapshot
                    stats = " ".join(f"{k} {v:2d}" for k, v in snapshot.stats.items())
                    print(
                        f"[{index:2d}/{len(logins)}] @{result.profile.login:18s} "
                        f"RTG {snapshot.rating:2d}  {snapshot.tier_stars}* "
                        f"{snapshot.tier:9s} {snapshot.archetype:18s} {stats}"
                    )
                except SigilError as exc:
                    failures += 1
                    print(f"[{index:2d}/{len(logins)}] @{login:18s} SKIPPED — {exc.message}")
                except Exception as exc:
                    failures += 1
                    print(f"[{index:2d}/{len(logins)}] @{login:18s} FAILED  — {exc}")

            # Be a good citizen: GitHub's secondary limits punish bursts.
            await asyncio.sleep(1.2)

        remaining = rate_limit_state.as_dict().get("remaining")
        if remaining is not None:
            print(f"\nGitHub rate limit remaining: {remaining}")
    finally:
        await client.aclose()
        await dispose_engine()

    print(f"\nSeeded {len(logins) - failures} of {len(logins)} profiles.")
    return 1 if failures == len(logins) else 0


async def seed_demo(count: int) -> int:
    """Synthetic profiles spread across the rating range, with history."""
    from app.core.db import dispose_engine, get_sessionmaker
    from app.models import GitHubProfile
    from app.scoring.engine import score_profile
    from app.scoring.population import load_reference_distribution
    from app.services import league
    from app.services import scout as scout_service

    sys.path.insert(0, str(API_DIR))
    from tests.factories import metrics_at_percentile

    distribution = load_reference_distribution()
    sessionmaker = get_sessionmaker()
    rng = random.Random(20261215)

    countries = [("US", "United States"), ("IN", "India"), ("DE", "Germany"),
                 ("GB", "United Kingdom"), ("BR", "Brazil"), (None, None)]
    orgs = ["acme-labs", "northwind", "orbital", "studio-nine", None]
    languages = ["Python", "TypeScript", "Rust", "Go", "C", "Ruby"]

    try:
        for index in range(count):
            percentile = (index + 0.5) / count
            login = f"demo-{index + 1:02d}"
            metrics = metrics_at_percentile(percentile, login=login)
            language = languages[index % len(languages)]
            metrics["top_language"] = language
            metrics["language_share"] = {language: 72.0, "Shell": 14.0, "Makefile": 14.0}
            country, country_name = countries[index % len(countries)]
            organization = orgs[index % len(orgs)]

            async with sessionmaker() as session:
                profile = await scout_service.get_profile(session, login)
                if profile is None:
                    profile = GitHubProfile(
                        github_id=900_000 + index,
                        login=login,
                        login_lower=login,
                        name=f"Demo Driver {index + 1}",
                        bio="Synthetic profile created by scripts/seed.py --demo.",
                        avatar_url=None,
                        country=country,
                        country_name=country_name,
                        organization=organization,
                        top_language=language,
                        followers=int(metrics.get("followers") or 0),
                        following=80,
                        public_repos=int(metrics.get("repos_substantial") or 0),
                        github_created_at=datetime.now(UTC)
                        - timedelta(days=int(float(metrics.get("account_age_years", 2)) * 365)),
                        player_number=int(metrics.get("player_number") or 1),
                        last_fetched_at=datetime.now(UTC),
                    )
                    session.add(profile)
                    await session.flush()
                else:
                    profile.country = country
                    profile.country_name = country_name
                    profile.organization = organization
                    profile.top_language = language

                # Twelve weeks of history, drifting toward the final rating, so
                # the trend charts have something real to draw.
                for weeks_ago in range(11, -1, -1):
                    drift = rng.uniform(-0.06, 0.0) * weeks_ago / 11
                    historical = metrics_at_percentile(
                        max(0.0, min(1.0, percentile + drift)), login=login
                    )
                    historical["top_language"] = language
                    historical["language_share"] = metrics["language_share"]
                    computed_at = datetime.now(UTC) - timedelta(weeks=weeks_ago)
                    card = score_profile(historical, distribution, computed_at=computed_at)
                    snapshot = await scout_service._store_snapshot(
                        session, profile, card, trigger="seed-demo"
                    )

                await scout_service._store_awards(session, profile, metrics, card)
                await league.record_rating_progress(session, profile, snapshot)
                await session.commit()

                print(
                    f"[{index + 1:2d}/{count}] @{login:10s} RTG {card.rating:2d}  "
                    f"{card.tier_stars}* {card.tier:9s} {card.archetype:18s} "
                    + " ".join(f"{k} {v:2d}" for k, v in card.stats.items())
                )
    finally:
        await dispose_engine()

    print(f"\nSeeded {count} synthetic profiles with 12 weeks of history each.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Synthetic data, no GitHub calls.")
    parser.add_argument("--count", type=int, default=20, help="How many profiles (demo mode).")
    parser.add_argument("--only", nargs="*", help="Scout only these handles.")
    parser.add_argument("--force", action="store_true", help="Ignore cached snapshots.")
    args = parser.parse_args()

    load_dotenv()
    configure_for_host()

    if sys.platform == "win32":
        loop_factory = asyncio.SelectorEventLoop
    else:
        loop_factory = asyncio.new_event_loop

    coro = (
        seed_demo(args.count)
        if args.demo
        else seed_scout(args.only or SAMPLE_PROFILES, force=args.force)
    )
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        return runner.run(coro)


if __name__ == "__main__":
    raise SystemExit(main())
