from fastapi import Response

from app.core.config import get_settings

REFRESH_COOKIE = "refresh_token"


def _cookie_kwargs() -> dict:
    settings = get_settings()
    return {
        "httponly": True,  # JavaScript cannot read it (the point of all this)
        "secure": settings.cookie_secure,  # HTTPS only when enabled
        "samesite": "lax",  # not sent on cross-site POSTs (CSRF protection)
        "path": settings.refresh_cookie_path,  # sent only to /auth/*
    }


def set_refresh_cookie(response: Response, token: str) -> None:
    max_age = get_settings().refresh_token_expire_days * 24 * 3600
    response.set_cookie(REFRESH_COOKIE, token, max_age=max_age, **_cookie_kwargs())


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, **_cookie_kwargs())
