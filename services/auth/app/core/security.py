"""Security primitives: JWT handling and password hashing."""

import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from jose import JWTError, jwt

from app.core.config import get_settings

_hasher = PasswordHasher()

_DUMMY_HASH = _hasher.hash("throwaway-password-for-timing")


def hash_password(password: str) -> str:
    """Hash a password with argon2id."""
    return _hasher.hash(password)


def _is_legacy_hash(stored_hash: str) -> bool:
    """Legacy format: unsalted SHA-256 hex digest (no `$argon2` prefix)."""
    return not stored_hash.startswith("$argon2")


def _verify_argon2(stored_hash: str, plain_password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, plain_password)
    except (VerificationError, InvalidHashError):
        return False


def verify_password(plain_password: str, stored_hash: str | None) -> bool:
    """Check a password. Also accepts legacy SHA-256 hashes until the are upgraded."""
    if not stored_hash:
        # No password set (e.g. OAuth-only account) or no such user
        _verify_argon2(_DUMMY_HASH, plain_password)
        return False
    if _is_legacy_hash(stored_hash):
        # TODO: remove this branch once all active users have logged in once.
        legacy = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(legacy, stored_hash)
    return _verify_argon2(stored_hash, plain_password)


def needs_rehash(stored_hash: str | None) -> bool:
    """True for legacy hashes and for argon2 hashes made with outdated parametres."""
    if not stored_hash:
        return False
    return _is_legacy_hash(stored_hash) or _hasher.check_needs_rehash(stored_hash)


def create_jwt_token(user_data: dict, expires_delta: timedelta | None = None) -> str:
    """Generate a signed JWT from the user information."""
    settings = get_settings()
    expires_delta = expires_delta or timedelta(
        minutes=settings.access_token_expire_minutes
    )
    expire = datetime.now(UTC) + expires_delta
    payload = {
        "sub": user_data["username"],
        "user_data": user_data,
        "exp": expire,
    }

    return jwt.encode(
        payload,
        settings.jwt_key.get_secret_value(),
        algorithm=settings.algorithm,
    )


def decode_jwt_token(token: str) -> dict | None:
    """Decode a JWT and return its payload, or None if the token is invalid."""
    settings = get_settings()

    try:
        return jwt.decode(
            token,
            settings.jwt_key.get_secret_value(),
            algorithms=[settings.algorithm],
        )
    except JWTError:
        return None


def generate_refresh_token() -> str:
    """Opaque 256-bit random token, handed to the browser in an httpOnly cookie."""
    return token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    """SHA-256 is enough here: the token already carries 256 bits of randomness."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
