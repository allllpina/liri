"""Security primitives: JWT decoding."""

from jose import JWTError, jwt

from app.core.config import get_settings


def decode_jwt_token(token: str) -> dict:
    """Decode a JWT and return its payload.

    Raises ValueError for an invalid token (behaviour kept as is, see roadmap 0.7).
    """
    settings = get_settings()

    try:
        return jwt.decode(
            token,
            settings.jwt_key.get_secret_value(),
            algorithms=[settings.algorithm],
        )
    except JWTError:
        raise ValueError("Invalid Token")
