"""Authenticated Sigil accounts and their GitHub profile cache."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDType, uuid_pk

if TYPE_CHECKING:
    from app.models.apikey import ApiKey
    from app.models.award import UserAward
    from app.models.garage import GarageItem
    from app.models.score import ScoreSnapshot


class User(Base, TimestampMixin):
    """Someone who signed in with GitHub OAuth.

    A profile can be scouted without ever creating a User row; this table only
    exists for people who logged in to use the garage, live versus or league.
    """

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    github_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    login: Mapped[str] = mapped_column(String(39), unique=True, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(String(255))
    avatar_url: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(String(320))

    # OAuth token, used only to read on the user's behalf. Never sent to a client.
    access_token: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[str] = mapped_column(String(255), default="read:user", nullable=False)
    # True once the user has explicitly opted in to counting private contributions.
    include_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    garage_items: Mapped[list[GarageItem]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", lazy="selectin"
    )
    api_keys: Mapped[list[ApiKey]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class GitHubProfile(Base, TimestampMixin):
    """Cached, normalised copy of a GitHub account's public profile.

    Kept separate from ``users`` because most scouted profiles never sign in.
    """

    __tablename__ = "github_profiles"
    __table_args__ = (
        Index("ix_github_profiles_country", "country"),
        Index("ix_github_profiles_org", "organization"),
        Index("ix_github_profiles_top_language", "top_language"),
        Index("ix_github_profiles_login_lower", "login_lower", unique=True),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    github_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    login: Mapped[str] = mapped_column(String(39), nullable=False)
    # Lowercase mirror: GitHub logins are case-insensitive for lookup.
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False)

    name: Mapped[str | None] = mapped_column(String(255))
    bio: Mapped[str | None] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    company: Mapped[str | None] = mapped_column(String(255))
    location_raw: Mapped[str | None] = mapped_column(String(255))
    website: Mapped[str | None] = mapped_column(Text)
    twitter: Mapped[str | None] = mapped_column(String(64))

    # Derived leaderboard dimensions.
    country: Mapped[str | None] = mapped_column(String(2))
    country_name: Mapped[str | None] = mapped_column(String(80))
    organization: Mapped[str | None] = mapped_column(String(160))
    top_language: Mapped[str | None] = mapped_column(String(64))

    is_organization: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_hireable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    followers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    following: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    public_repos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    github_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Player number shown on the card. Stable per profile, 1..99.
    player_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Raw GraphQL payload, trimmed. Useful for re-scoring without re-fetching.
    raw: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    etag: Mapped[str | None] = mapped_column(String(128))
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="SET NULL")
    )

    snapshots: Mapped[list[ScoreSnapshot]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
    awards: Mapped[list[UserAward]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )
