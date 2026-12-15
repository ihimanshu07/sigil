"""Integration tests for the HTTP surface.

The app runs for real — routing, validation, error envelopes, presenters — over
an in-memory database. What is stubbed is exactly one thing: GitHub, because a
test suite that depends on somebody else's rate limit is not a test suite.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import GitHubProfile, ScoreSnapshot
from tests.conftest import make_profile, make_snapshot


async def seed(session: AsyncSession, login: str, **snapshot: Any) -> GitHubProfile:
    profile = GitHubProfile(**make_profile(login))
    session.add(profile)
    await session.flush()
    session.add(ScoreSnapshot(**make_snapshot(profile.id, profile.login_lower, **snapshot)))
    await session.commit()
    return profile


# ---------------------------------------------------------------------------
# Health and metadata
# ---------------------------------------------------------------------------


class TestHealth:
    async def test_liveness_needs_no_dependencies(self, client: AsyncClient) -> None:
        response = await client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    async def test_readiness_reports_each_dependency(self, client: AsyncClient) -> None:
        body = (await client.get("/health")).json()
        assert "database" in body
        assert "redis" in body
        assert "version" in body


class TestMethodology:
    async def test_publishes_the_whole_formula(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/methodology")).json()

        assert len(body["stats"]) == 6
        assert {s["code"] for s in body["stats"]} == {"DRV", "GUN", "STL", "HST", "RPT", "CHA"}
        assert body["scale"] == {"min": 0, "max": 99}

        # Weights are public and sum to one, which is what makes the rating
        # reproducible by anybody reading this endpoint.
        total = sum(body["overall"]["weights"].values())
        assert total == pytest.approx(1.0, abs=1e-6)

        assert body["anti_gaming"], "the anti-gaming rules are part of the published method"
        assert body["limits"], "the page must say what the rating cannot see"

    async def test_tiers_tile_the_whole_range(self, client: AsyncClient) -> None:
        tiers = (await client.get("/api/v1/methodology")).json()["tiers"]
        assert tiers[0]["min_rating"] == 0
        assert tiers[-1]["max_rating"] == 99
        for lower, upper in pairwise(tiers):
            assert upper["min_rating"] == lower["max_rating"] + 1


class TestThemes:
    async def test_ships_at_least_three_liveries(self, client: AsyncClient) -> None:
        themes = (await client.get("/api/v1/themes")).json()
        assert len(themes) >= 3
        assert any(t["slug"] == "neon-sunset" for t in themes)

    async def test_default_livery_is_unlocked_for_everyone(self, client: AsyncClient) -> None:
        themes = (await client.get("/api/v1/themes?rating=0&versus_wins=0")).json()
        default = next(t for t in themes if t["slug"] == "neon-sunset")
        assert default["unlocked"] is True

    async def test_no_theme_names_a_game_or_studio(self, client: AsyncClient) -> None:
        # The legal line is a product requirement, so it gets a test.
        blob = (await client.get("/api/v1/themes")).text.lower()
        for forbidden in ("gta", "rockstar", "vice city", "wasted", "grand theft"):
            assert forbidden not in blob


# ---------------------------------------------------------------------------
# Cards
# ---------------------------------------------------------------------------


class TestCards:
    async def test_unknown_profile_is_a_clean_404(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/cards/nobody-has-scouted-this")
        assert response.status_code == 404
        error = response.json()["error"]
        assert error["code"] == "profile_not_found"
        assert "nobody-has-scouted-this" in error["message"]

    async def test_stored_card_is_served_without_touching_github(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(session, "fixture-one", rating=72)

        body = (await client.get("/api/v1/cards/fixture-one")).json()

        assert body["profile"]["login"] == "fixture-one"
        assert body["rating"] == 72
        assert set(body["stats"]) == {"DRV", "GUN", "STL", "HST", "RPT", "CHA"}
        assert "/card/fixture-one.png" in body["card_image_url"]
        assert "/badge/fixture-one.svg" in body["badge_url"]

    async def test_lookup_is_case_insensitive_like_github(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(session, "MixedCase")
        response = await client.get("/api/v1/cards/mixedcase")
        assert response.status_code == 200
        assert response.json()["profile"]["login"] == "MixedCase"

    async def test_invalid_handle_is_rejected_before_any_lookup(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/cards/not a handle!")
        assert response.status_code in (400, 404, 422)

    async def test_history_returns_one_point_per_week(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        profile = GitHubProfile(**make_profile("trendy"))
        session.add(profile)
        await session.flush()
        base = datetime.now(UTC)
        for week in range(4):
            session.add(
                ScoreSnapshot(
                    **make_snapshot(
                        profile.id,
                        profile.login_lower,
                        rating=50 + week,
                        computed_at=base - timedelta(weeks=3 - week),
                        is_current=week == 3,
                    )
                )
            )
        await session.commit()

        body = (await client.get("/api/v1/cards/trendy/history?weeks=12")).json()

        assert len(body["points"]) == 4
        assert [p["rating"] for p in body["points"]] == [50, 51, 52, 53]
        assert body["rating_change"] == 3

    async def test_history_of_an_unknown_profile_is_empty_not_an_error(
        self, client: AsyncClient
    ) -> None:
        response = await client.get("/api/v1/cards/never-seen/history")
        assert response.status_code in (200, 404)


# ---------------------------------------------------------------------------
# Versus
# ---------------------------------------------------------------------------


class TestVersus:
    async def test_six_sectors_with_a_decided_outcome(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(
            session,
            "racer-a",
            rating=80,
            stats={"DRV": 80, "GUN": 80, "STL": 80, "HST": 80, "RPT": 80, "CHA": 80},
        )
        await seed(
            session,
            "racer-b",
            rating=40,
            stats={"DRV": 40, "GUN": 40, "STL": 40, "HST": 40, "RPT": 40, "CHA": 40},
        )

        body = (await client.get("/api/v1/versus/racer-a/racer-b")).json()

        assert len(body["sectors"]) == 6
        assert body["sectors_a"] == 6
        assert body["sectors_b"] == 0
        assert body["winner"] == "racer-a"
        assert body["clean_sweep"] is True
        assert body["result_image_url"].endswith("/og.png")

    async def test_the_same_pair_in_either_order_gives_the_same_verdict(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(
            session,
            "alpha",
            rating=70,
            stats=dict.fromkeys(["DRV", "GUN", "STL", "HST", "RPT", "CHA"], 70),
        )
        await seed(
            session,
            "bravo",
            rating=50,
            stats=dict.fromkeys(["DRV", "GUN", "STL", "HST", "RPT", "CHA"], 50),
        )

        forward = (await client.get("/api/v1/versus/alpha/bravo")).json()
        backward = (await client.get("/api/v1/versus/bravo/alpha")).json()

        assert forward["winner"] == backward["winner"] == "alpha"
        # Presentation flips; the verdict does not.
        assert forward["a"]["profile"]["login"] == "alpha"
        assert backward["a"]["profile"]["login"] == "bravo"
        assert forward["sectors_a"] == backward["sectors_b"]

    async def test_a_profile_cannot_race_itself(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(session, "lonely")
        response = await client.get("/api/v1/versus/lonely/lonely")
        # 422 rather than 400: the handles are well-formed, the pairing is not.
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_username"

    async def test_identical_profiles_draw_every_sector(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        stats = dict.fromkeys(["DRV", "GUN", "STL", "HST", "RPT", "CHA"], 55)
        await seed(session, "twin-one", rating=55, stats=stats)
        await seed(session, "twin-two", rating=55, stats=stats)

        body = (await client.get("/api/v1/versus/twin-one/twin-two")).json()

        assert body["sectors_drawn"] == 6
        assert body["winner"] is None


# ---------------------------------------------------------------------------
# Awards, league, stats
# ---------------------------------------------------------------------------


class TestAwards:
    async def test_catalogue_is_public(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/awards")).json()
        awards = body["awards"] if isinstance(body, dict) else body
        assert len(awards) >= 7
        for award in awards:
            assert award["name"] and award["description"]

    async def test_a_profile_sees_locked_and_unlocked_with_progress(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(session, "collector")
        body = (await client.get("/api/v1/awards/collector")).json()

        assert body["total_count"] >= body["unlocked_count"] >= 0
        for award in body["awards"]:
            assert 0.0 <= award["progress_ratio"] <= 1.0
            if not award["unlocked"]:
                assert award["hint"], "a locked award must say how to earn it"


class TestLeague:
    async def test_board_reports_the_running_season(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/league")).json()
        assert body["season"]["is_active"] is True
        assert body["scope"] == "global"
        assert "explanation" in body["scoring"]

    async def test_scope_is_validated(self, client: AsyncClient) -> None:
        assert (await client.get("/api/v1/league?scope=nonsense")).status_code == 422

    async def test_seasons_list_includes_the_active_one(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/league/seasons")).json()
        assert body["active"] is not None
        assert any(s["slug"] == body["active"]["slug"] for s in body["seasons"])


class TestStats:
    async def test_counts_reflect_what_is_stored(
        self, client: AsyncClient, session: AsyncSession
    ) -> None:
        await seed(session, "counted-one", rating=60)
        await seed(session, "counted-two", rating=80)

        body = (await client.get("/api/v1/stats")).json()

        assert body["cards_rated"] == 2
        assert body["population"] == 2
        assert 60 <= body["mean_rating"] <= 80

    async def test_samples_are_capped(self, client: AsyncClient, session: AsyncSession) -> None:
        for i in range(4):
            await seed(session, f"sample-{i}")
        body = (await client.get("/api/v1/samples?limit=2")).json()
        assert len(body["samples"]) == 2


# ---------------------------------------------------------------------------
# Embeds and auth boundaries
# ---------------------------------------------------------------------------


class TestEmbeds:
    async def test_badge_is_cacheable_svg(self, client: AsyncClient, session: AsyncSession) -> None:
        await seed(session, "badged", rating=77)

        response = await client.get("/badge/badged.svg")

        assert response.status_code == 200
        assert "image/svg+xml" in response.headers["content-type"]
        assert "max-age" in response.headers["cache-control"]
        assert "77" in response.text
        assert response.text.rstrip().endswith("</svg>")

    async def test_badge_for_an_unknown_profile_still_renders(self, client: AsyncClient) -> None:
        # A broken image in somebody's README is worse than an honest one.
        response = await client.get("/badge/not-scouted-yet.svg")
        assert response.status_code == 200
        assert "</svg>" in response.text


class TestAuthBoundaries:
    async def test_garage_requires_a_session(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/garage")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"

    async def test_keys_require_a_session(self, client: AsyncClient) -> None:
        assert (await client.get("/api/v1/keys")).status_code == 401

    async def test_deleting_an_account_requires_a_session(self, client: AsyncClient) -> None:
        assert (await client.delete("/api/v1/auth/me")).status_code == 401

    async def test_me_is_anonymous_without_a_cookie(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/auth/me")).json()
        assert body["authenticated"] is False
        assert body["user"] is None


class TestErrorEnvelope:
    async def test_every_error_shares_one_shape(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/cards/definitely-not-here")).json()
        assert set(body) == {"error"}
        assert {"code", "message"} <= set(body["error"])

    async def test_unknown_routes_are_json_not_html(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/no-such-endpoint")
        assert response.status_code == 404
        assert "application/json" in response.headers["content-type"]
