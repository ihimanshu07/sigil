"""API keys for the public REST API.

Keys are shown once at creation and stored only as a SHA-256 hash, so a
database leak cannot be replayed against the API.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import ApiKey, User

KEY_PREFIX = "sgl_"


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def generate_key() -> tuple[str, str, str]:
    """``(plaintext, prefix, hash)``. The plaintext is never stored."""
    raw = f"{KEY_PREFIX}{secrets.token_urlsafe(32)}"
    return raw, raw[: len(KEY_PREFIX) + 6], _hash(raw)


async def create_key(
    session: AsyncSession, user: User, name: str, *, rate_limit: int | None = None
) -> tuple[ApiKey, str]:
    raw, prefix, key_hash = generate_key()
    key = ApiKey(
        user_id=user.id,
        name=name[:64] or "Untitled key",
        prefix=prefix,
        key_hash=key_hash,
        rate_limit_per_hour=rate_limit or settings.rate_limit_default_api_key_per_hour,
    )
    session.add(key)
    await session.flush()
    return key, raw


async def resolve_key(session: AsyncSession, raw: str | None) -> ApiKey | None:
    """Look up an active key by its plaintext, touching its usage counters."""
    if not raw or not raw.startswith(KEY_PREFIX):
        return None
    key = (
        await session.execute(select(ApiKey).where(ApiKey.key_hash == _hash(raw)))
    ).scalar_one_or_none()
    if key is None or not key.is_active or key.revoked_at is not None:
        return None
    if key.expires_at is not None and key.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        return None

    key.last_used_at = datetime.now(UTC)
    key.request_count += 1
    return key


async def list_keys(session: AsyncSession, user: User) -> list[ApiKey]:
    rows = (
        (
            await session.execute(
                select(ApiKey)
                .where(ApiKey.user_id == user.id, ApiKey.revoked_at.is_(None))
                .order_by(ApiKey.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def revoke_key(session: AsyncSession, user: User, key_id: Any) -> bool:
    key = (
        await session.execute(select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id))
    ).scalar_one_or_none()
    if key is None:
        return False
    key.is_active = False
    key.revoked_at = datetime.now(UTC)
    return True
