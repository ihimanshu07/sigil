"""Unlockable awards and who has them."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDType, uuid_pk

if TYPE_CHECKING:
    from app.models.user import GitHubProfile


class Award(Base, TimestampMixin):
    """Catalogue row for one award. Seeded from ``app/awards/catalogue.py``."""

    __tablename__ = "awards"

    id: Mapped[uuid.UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(48), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    # Short line telling a locked user exactly what to do.
    hint: Mapped[str] = mapped_column(Text, nullable=False, default="")
    icon: Mapped[str] = mapped_column(String(32), nullable=False, default="star")
    tier: Mapped[str] = mapped_column(String(16), nullable=False, default="bronze")
    category: Mapped[str] = mapped_column(String(24), nullable=False, default="general")
    # Target value used to draw the progress bar, when the award is countable.
    target: Mapped[float | None] = mapped_column(Numeric(12, 2))
    sort_order: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class UserAward(Base, TimestampMixin):
    """A profile's state for one award: unlocked, or partway there."""

    __tablename__ = "user_awards"
    __table_args__ = (
        UniqueConstraint("profile_id", "award_slug", name="uq_user_award"),
        Index("ix_user_awards_profile", "profile_id", "unlocked"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("github_profiles.id", ondelete="CASCADE"), nullable=False
    )
    award_slug: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    unlocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    progress: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    target: Mapped[float | None] = mapped_column(Numeric(12, 2))
    unlocked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSONType)

    profile: Mapped[GitHubProfile] = relationship(back_populates="awards")
