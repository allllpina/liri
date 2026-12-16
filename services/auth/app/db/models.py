"""SQLAlchemy ORM models."""

from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    MetaData,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Deterministic constraint names: later migrations (drop/alter a constraint)
# refer to them, and Alembic autogenerate stays stable.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class ToDictMixin:
    def to_dict(self, columns: list[str] | None = None) -> dict:
        """Return a dict with the selected columns (or all of them)."""
        mapper = inspect(self).mapper
        data = {}

        for c in mapper.column_attrs:
            key = c.key
            if columns is None or key in columns:
                data[key] = getattr(self, key)
        return data


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base, ToDictMixin):
    __tablename__ = "users"

    __table_args__ = (
        # One local account per external identity; NULL pairs (password users) are allowed.
        UniqueConstraint("oauth_provider", "oauth_sub", name="uq_users_oauth_identity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str | None] = mapped_column(String(255), unique=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_oauth_user: Mapped[bool] = mapped_column(default=False, server_default=false())
    oauth_provider: Mapped[str | None] = mapped_column(String(50))
    oauth_sub: Mapped[str | None] = mapped_column(String(255), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )


class RefreshToken(Base):
    """One refresh token of a login session.

    Tokens rotate on every use; all rotations of one login share a family, so a
    reused (stolen) token lets us revoke the whole session at once. Only the
    SHA-256 of the token is stored, never the token itself.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    family_id: Mapped[str] = mapped_column(String(36), index=True)  # uuid4 per login
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now()
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
