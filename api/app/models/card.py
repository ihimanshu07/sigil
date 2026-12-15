"""Rendered card images, cached per theme and snapshot version."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDType, uuid_pk


class Card(Base, TimestampMixin):
    """A rendered PNG for (profile, theme, snapshot, size).

    The renderer is deterministic, so a row here is purely a cache record: it
    lets the CDN key stay stable until the snapshot changes.
    """

    __tablename__ = "cards"
    __table_args__ = (
        UniqueConstraint("profile_id", "theme", "snapshot_id", "size", name="uq_card_variant"),
        Index("ix_cards_lookup", "login_lower", "theme", "size"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("github_profiles.id", ondelete="CASCADE"), nullable=False
    )
    snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("score_snapshots.id", ondelete="CASCADE"), nullable=False
    )
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False)
    theme: Mapped[str] = mapped_column(String(32), nullable=False, default="neon-sunset")
    size: Mapped[str] = mapped_column(String(24), nullable=False, default="card")
    image_url: Mapped[str | None] = mapped_column(Text)
    width: Mapped[int] = mapped_column(Integer, default=512, nullable=False)
    height: Mapped[int] = mapped_column(Integer, default=775, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    rendered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
