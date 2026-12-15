"""Head-to-head results."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDType, uuid_pk


class Match(Base, TimestampMixin):
    """One race between two profiles over six sectors.

    ``login_a``/``login_b`` are stored in lexical order so the same pair always
    produces the same row and ``GET /versus/{a}/{b}`` can be cached either way
    round. ``winner`` holds the winning login, or NULL for a draw.
    """

    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint(
            "login_a", "login_b", "snapshot_a_id", "snapshot_b_id", name="uq_match_pair_snapshots"
        ),
        Index("ix_matches_pair", "login_a", "login_b", "created_at"),
        Index("ix_matches_winner", "winner", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    login_a: Mapped[str] = mapped_column(String(39), nullable=False)
    login_b: Mapped[str] = mapped_column(String(39), nullable=False)
    display_a: Mapped[str] = mapped_column(String(39), nullable=False)
    display_b: Mapped[str] = mapped_column(String(39), nullable=False)

    snapshot_a_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("score_snapshots.id", ondelete="SET NULL")
    )
    snapshot_b_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("score_snapshots.id", ondelete="SET NULL")
    )

    rating_a: Mapped[int] = mapped_column(Integer, nullable=False)
    rating_b: Mapped[int] = mapped_column(Integer, nullable=False)
    sectors_a: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sectors_b: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Indexed via ix_matches_winner below, which also covers created_at.
    winner: Mapped[str | None] = mapped_column(String(39))
    margin: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # [{"stat":"DRV","a":72,"b":64,"winner":"a","delta":8}, ...]
    sectors: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    # Set when the race was watched live over WebSockets.
    room_code: Mapped[str | None] = mapped_column(String(12), index=True)
    mode: Mapped[str] = mapped_column(String(16), default="static", nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
