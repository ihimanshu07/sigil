"""Score snapshots: the scoring engine's immutable output."""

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
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDType, uuid_pk

if TYPE_CHECKING:
    from app.models.user import GitHubProfile


class ScoreSnapshot(Base, TimestampMixin):
    """One scoring run for one profile.

    Snapshots are append-only: the 12-week trend charts and the weekly league
    both read history straight off this table, so rows are never updated in
    place. ``is_current`` marks the newest row per profile for fast lookups.
    """

    __tablename__ = "score_snapshots"
    __table_args__ = (
        UniqueConstraint("profile_id", "computed_at", name="uq_snapshot_profile_time"),
        Index("ix_snapshots_profile_current", "profile_id", "is_current"),
        Index("ix_snapshots_rating_current", "rating", "is_current"),
        Index("ix_snapshots_iso_week", "iso_year", "iso_week"),
        # Percentile queries scan one stat column across all current rows.
        Index("ix_snapshots_current_drv", "is_current", "drv"),
        Index("ix_snapshots_current_gun", "is_current", "gun"),
        Index("ix_snapshots_current_stl", "is_current", "stl"),
        Index("ix_snapshots_current_hst", "is_current", "hst"),
        Index("ix_snapshots_current_rpt", "is_current", "rpt"),
        Index("ix_snapshots_current_cha", "is_current", "cha"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("github_profiles.id", ondelete="CASCADE"), nullable=False
    )
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False, index=True)

    # --- Headline numbers ----------------------------------------------------
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    tier: Mapped[str] = mapped_column(String(24), nullable=False)
    tier_stars: Mapped[int] = mapped_column(Integer, nullable=False)
    archetype: Mapped[str] = mapped_column(String(48), nullable=False)
    archetype_slug: Mapped[str] = mapped_column(String(48), nullable=False)

    # --- The six stats -------------------------------------------------------
    drv: Mapped[int] = mapped_column(Integer, nullable=False)
    gun: Mapped[int] = mapped_column(Integer, nullable=False)
    stl: Mapped[int] = mapped_column(Integer, nullable=False)
    hst: Mapped[int] = mapped_column(Integer, nullable=False)
    rpt: Mapped[int] = mapped_column(Integer, nullable=False)
    cha: Mapped[int] = mapped_column(Integer, nullable=False)

    # --- Everything behind the numbers ---------------------------------------
    # {"DRV": {"score": 72, "sub_metrics": {...}, "explanation": "..."} , ...}
    stat_details: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    # Raw GitHub metrics the engine consumed, for full transparency.
    raw_metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    # Percentile of this profile against the scored population, per stat.
    percentiles: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    # Anti-gaming adjustments that were applied, with reasons.
    penalties: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    languages: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    weights: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)

    engine_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1.0.0")
    population_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trigger: Mapped[str] = mapped_column(String(16), default="on_demand", nullable=False)

    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    iso_year: Mapped[int] = mapped_column(Integer, nullable=False)
    iso_week: Mapped[int] = mapped_column(Integer, nullable=False)

    profile: Mapped[GitHubProfile] = relationship(back_populates="snapshots")

    @property
    def stats(self) -> dict[str, int]:
        return {
            "DRV": self.drv,
            "GUN": self.gun,
            "STL": self.stl,
            "HST": self.hst,
            "RPT": self.rpt,
            "CHA": self.cha,
        }


class ScoutRequest(Base):
    """Audit trail of scout calls: powers the 'N cards rated' counter and
    per-IP rate limiting fallback when Redis is cold."""

    __tablename__ = "scout_requests"
    __table_args__ = (Index("ix_scout_requests_login", "login_lower"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False)
    # Salted hash, never the raw address.
    ip_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    user_agent: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(24), default="web", nullable=False)
    cache_hit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ok", nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
