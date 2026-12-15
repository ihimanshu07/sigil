"""Saved cards and rivals."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDType, uuid_pk

if TYPE_CHECKING:
    from app.models.user import User


class GarageItem(Base, TimestampMixin):
    """One saved profile in a signed-in user's garage.

    ``kind`` separates cards the user collected from rivals they race, so both
    lists come out of one table with one index.
    """

    __tablename__ = "garage_items"
    __table_args__ = (
        UniqueConstraint("user_id", "login_lower", "kind", name="uq_garage_entry"),
        Index("ix_garage_user_kind", "user_id", "kind", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("github_profiles.id", ondelete="SET NULL")
    )
    login_lower: Mapped[str] = mapped_column(String(39), nullable=False)
    display_login: Mapped[str] = mapped_column(String(39), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="card", nullable=False)
    theme: Mapped[str] = mapped_column(String(32), default="neon-sunset", nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    # Rating at save time, so the garage can show "+3 since you saved it".
    rating_at_save: Mapped[int | None] = mapped_column()
    last_refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User] = relationship(back_populates="garage_items")
