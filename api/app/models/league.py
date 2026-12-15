"""Weekly championship seasons and points."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDType, uuid_pk


class LeagueSeason(Base, TimestampMixin):
    """One ISO week of competition. Exactly one row has ``is_active``."""

    __tablename__ = "league_seasons"
    __table_args__ = (
        UniqueConstraint("iso_year", "iso_week", name="uq_season_week"),
        Index("ix_seasons_active", "is_active"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    iso_year: Mapped[int] = mapped_column(Integer, nullable=False)
    iso_week: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Frozen podium once the week closes, so history reads need no joins.
    final_standings: Mapped[dict[str, Any] | None] = mapped_column(JSONType)


class LeaguePoint(Base, TimestampMixin):
    """A profile's running points for one season.

    Points come from two sources, kept apart so the league page can explain
    itself: rating gains over the week, and head-to-head wins.
    """

    __tablename__ = "league_points"
    __table_args__ = (
        UniqueConstraint("season_id", "login_lower", name="uq_points_season_login"),
        # The four leaderboard scopes, each a single index scan.
        Index("ix_points_global", "season_id", "points"),
        Index("ix_points_country", "season_id", "country", "points"),
        Index("ix_points_org", "season_id", "organization", "points"),
        Index("ix_points_language", "season_id", "language", "points"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    season_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("league_seasons.id", ondelete="CASCADE"), nullable=False
    )
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("github_profiles.id", ondelete="CASCADE")
    )
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False)
    display_login: Mapped[str] = mapped_column(String(39), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(512))

    points: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    rating_points: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    versus_points: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)

    rating_start: Mapped[int | None] = mapped_column(Integer)
    rating_now: Mapped[int | None] = mapped_column(Integer)
    rating_delta: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    versus_wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    versus_losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Denormalised leaderboard dimensions, copied from the profile at write time.
    country: Mapped[str | None] = mapped_column(String(2))
    country_name: Mapped[str | None] = mapped_column(String(80))
    organization: Mapped[str | None] = mapped_column(String(160))
    language: Mapped[str | None] = mapped_column(String(64))
