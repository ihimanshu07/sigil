"""Test fixtures.

Unit tests need only the bundled reference distribution. The integration tests
additionally run the real FastAPI app over an in-memory SQLite database with a
stubbed GitHub client, so the whole request path is covered without services,
credentials or a network.
"""

from __future__ import annotations

import os

# Point the app at SQLite before anything imports settings. Otherwise the
# health check and any code outside the dependency system would open a real
# Postgres connection, and the suite would need a database to run at all.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-anywhere-real")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.deps import db_session
from app.core.db import Base
from app.main import app
from app.scoring.population import Distribution, load_reference_distribution


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[Any]:
    """A fresh in-memory database per test, with the full schema.

    StaticPool matters: without it every connection gets its own blank
    ``:memory:`` database and the schema vanishes between statements.
    """
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        future=True,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def sessionmaker(engine: Any) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture
async def session(sessionmaker: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        yield session
        await session.commit()


@pytest_asyncio.fixture
async def client(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    """The app, wired to the test database."""

    async def override() -> AsyncIterator[AsyncSession]:
        async with sessionmaker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    # `db_session` is what the routes depend on; overriding the function it
    # wraps would have no effect.
    app.dependency_overrides[db_session] = override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Fixture data
# ---------------------------------------------------------------------------


def make_profile(login: str, **overrides: Any) -> dict[str, Any]:
    """A GitHubProfile row's worth of fields."""
    base: dict[str, Any] = {
        "id": uuid.uuid4(),
        "github_id": abs(hash(login)) % 10_000_000,
        "login": login,
        "login_lower": login.lower(),
        "name": login.title(),
        "bio": "Fixture profile.",
        "avatar_url": None,
        "company": None,
        "location_raw": "Lisbon, Portugal",
        "country": "PT",
        "country_name": "Portugal",
        "organization": "fixtures",
        "top_language": "Python",
        "is_organization": False,
        "is_bot": False,
        "followers": 120,
        "following": 30,
        "public_repos": 22,
        "github_created_at": datetime.now(UTC) - timedelta(days=2000),
        "player_number": 7,
        "last_fetched_at": datetime.now(UTC),
    }
    base.update(overrides)
    return base


def make_snapshot(profile_id: uuid.UUID, login_lower: str, **overrides: Any) -> dict[str, Any]:
    """A current ScoreSnapshot row's worth of fields."""
    now = overrides.pop("computed_at", datetime.now(UTC))
    iso = now.isocalendar()
    stats = overrides.pop(
        "stats", {"DRV": 70, "GUN": 65, "STL": 60, "HST": 55, "RPT": 50, "CHA": 45}
    )
    base: dict[str, Any] = {
        "id": uuid.uuid4(),
        "profile_id": profile_id,
        "login_lower": login_lower,
        "rating": overrides.pop("rating", 61),
        "tier": "Rising",
        "tier_stars": 3,
        "archetype": "Night Coder",
        "archetype_slug": "night-coder",
        "drv": stats["DRV"],
        "gun": stats["GUN"],
        "stl": stats["STL"],
        "hst": stats["HST"],
        "rpt": stats["RPT"],
        "cha": stats["CHA"],
        "stat_details": {},
        "raw_metrics": {"contributions_capped": 900, "stars_total": 400},
        "percentiles": {},
        "penalties": {},
        "languages": {"top": "Python", "share": {"Python": 80.0, "Go": 20.0}},
        "weights": {"DRV": 0.22, "GUN": 0.20, "STL": 0.15, "HST": 0.15, "RPT": 0.16, "CHA": 0.12},
        "engine_version": "test",
        "population_size": 10,
        "is_current": True,
        "trigger": "fixture",
        "computed_at": now,
        "iso_year": iso[0],
        "iso_week": iso[1],
    }
    base.update(overrides)
    return base


class FakeRedis:
    """Just enough Redis for the cache, rate limiter and live rooms.

    Using this rather than skipping the cache keeps those code paths under
    test, and keeps the suite off the network: a real Redis that is merely
    *absent* costs a connection timeout on every call.
    """

    def __init__(self) -> None:
        self.store: dict[str, Any] = {}
        self.hashes: dict[str, dict[str, str]] = {}
        self.published: list[tuple[str, str]] = []

    async def get(self, key: str) -> Any:
        return self.store.get(key)

    async def set(self, key: str, value: Any, ex: int | None = None, nx: bool = False) -> bool:
        if nx and key in self.store:
            return False
        self.store[key] = value
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            removed += 1 if self.store.pop(key, None) is not None else 0
            self.hashes.pop(key, None)
        return removed

    async def incr(self, key: str) -> int:
        value = int(self.store.get(key, 0)) + 1
        self.store[key] = value
        return value

    async def expire(self, key: str, ttl: int) -> bool:
        return key in self.store or key in self.hashes

    async def ttl(self, key: str) -> int:
        return 60 if key in self.store else -2

    async def decr(self, key: str) -> int:
        value = int(self.store.get(key, 0)) - 1
        self.store[key] = value
        return value

    async def hset(
        self, key: str, field: str | None = None, value: Any = None, mapping: dict | None = None
    ) -> int:
        bucket = self.hashes.setdefault(key, {})
        if mapping:
            bucket.update({k: str(v) for k, v in mapping.items()})
        if field is not None:
            bucket[field] = str(value)
        return 1

    async def hget(self, key: str, field: str) -> Any:
        return self.hashes.get(key, {}).get(field)

    async def hgetall(self, key: str) -> dict[str, str]:
        return dict(self.hashes.get(key, {}))

    async def publish(self, channel: str, message: str) -> int:
        self.published.append((channel, message))
        return 1

    def pipeline(self) -> FakePipeline:
        return FakePipeline(self)

    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None


class FakePipeline:
    """Queues calls and replays them, which is all the cache helper needs."""

    def __init__(self, redis: FakeRedis) -> None:
        self.redis = redis
        self.queued: list[tuple[str, tuple[Any, ...]]] = []

    def incr(self, key: str) -> FakePipeline:
        self.queued.append(("incr", (key,)))
        return self

    def expire(self, key: str, ttl: int, nx: bool = False) -> FakePipeline:
        self.queued.append(("expire", (key, ttl)))
        return self

    async def execute(self) -> list[Any]:
        results = []
        for name, args in self.queued:
            results.append(await getattr(self.redis, name)(*args))
        self.queued.clear()
        return results


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch: pytest.MonkeyPatch) -> FakeRedis:
    fake = FakeRedis()
    monkeypatch.setattr("app.core.cache.get_redis", lambda: fake)
    monkeypatch.setattr("app.core.cache._client", fake, raising=False)
    return fake


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def reference() -> Distribution:
    return load_reference_distribution()
