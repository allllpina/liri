"""Refresh-token sessions: start, rotate and revoke."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import generate_refresh_token, hash_refresh_token
from app.db.models import RefreshToken, utcnow

# A token that was already rotated may be presented again within this window
# (two tabs, a retry after a lost response). It is rejected, but the session is
# NOT revoked. Reuse after the window is treated as theft.
REUSE_GRACE = timedelta(seconds=10)


class InvalidRefreshToken(Exception):
    """The refresh token is unknown, expired, revoked or was reused."""


def _expiry() -> datetime:
    return utcnow() + timedelta(days=get_settings().refresh_token_expire_days)


def _as_utc(value: datetime) -> datetime:
    # SQLite (used in tests) drops tzinfo; PostgreSQL returns aware datetimes.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


async def start_session(db: AsyncSession, user_id: int) -> str:
    """Begin a new login session (a new token family); return the raw token."""
    raw = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user_id,
            family_id=str(uuid4()),
            token_hash=hash_refresh_token(raw),
            expires_at=_expiry(),
        )
    )
    await db.commit()
    return raw


async def _revoke_family(db: AsyncSession, family_id: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    await db.commit()


async def rotate_session(db: AsyncSession, raw_token: str) -> tuple[int, str]:
    """Exchange a refresh token for a new one. Returns (user_id, new raw token)."""
    now = utcnow()
    row = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_refresh_token(raw_token),
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise InvalidRefreshToken

    # Atomic compare-and-set: of two concurrent requests with the same token,
    # only one can flip used_at from NULL.
    consumed = await db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == row.id, RefreshToken.used_at.is_(None))
        .values(used_at=now)
    )
    if consumed.rowcount != 1:
        await db.refresh(row)
        if row.used_at is not None and now - _as_utc(row.used_at) > REUSE_GRACE:
            await _revoke_family(db, row.family_id)  # a stale token came back: theft
        raise InvalidRefreshToken

    new_raw = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=row.user_id,
            family_id=row.family_id,  # same session, next link of the chain
            token_hash=hash_refresh_token(new_raw),
            expires_at=_expiry(),
        )
    )
    await db.commit()
    return row.user_id, new_raw


async def revoke_session(db: AsyncSession, raw_token: str) -> None:
    """Revoke the whole session the token belongs to (logout)."""
    row = (
        await db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == hash_refresh_token(raw_token)
            )
        )
    ).scalar_one_or_none()
    if row is not None:
        await _revoke_family(db, row.family_id)
