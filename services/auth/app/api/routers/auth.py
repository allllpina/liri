"""Authentication endpoints: registration, login, refresh, logout, Google OAuth."""

import asyncio
from urllib.parse import urlencode

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.cookies import REFRESH_COOKIE, clear_refresh_cookie, set_refresh_cookie
from app.core.config import get_settings
from app.core.limiter import LOGIN_LIMIT, REFRESH_LIMIT, REGISTER_LIMIT, limiter
from app.core.security import (
    create_jwt_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import TokenResponse, UserLogin, UserRegister
from app.services.sessions import (
    InvalidRefreshToken,
    revoke_session,
    rotate_session,
    start_session,
)

settings = get_settings()

auth_router = APIRouter(tags=["auth"])

oauth = OAuth()

oauth.register(
    name="google",
    client_id=settings.google_client_id.get_secret_value(),
    client_secret=settings.google_client_secret.get_secret_value(),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


def _access_token(user: User) -> str:
    return create_jwt_token(user_data={"id": user.id, "username": user.username})


async def unique_username(db: AsyncSession, base: str) -> str:
    """Derive a free username from a display name (OAuth users do not pick one)."""
    base = (base or "user").strip()[:50] or "user"
    candidate, n = base, 1
    while (await db.execute(select(User.id).where(User.username == candidate))).first():
        n += 1
        suffix = f"-{n}"
        candidate = f"{base[: 50 - len(suffix)]}{suffix}"
    return candidate


@auth_router.post("/register", response_model=TokenResponse)
@limiter.limit(REGISTER_LIMIT)
async def register(
    request: Request,
    response: Response,
    user: UserRegister,
    db: AsyncSession = Depends(get_db),
):
    if (await db.execute(select(User.id).where(User.email == user.email))).first():
        raise HTTPException(
            status_code=409, detail="User with this email already exists"
        )
    if (
        await db.execute(select(User.id).where(User.username == user.username))
    ).first():
        raise HTTPException(
            status_code=409, detail="User with this username already exists"
        )

    user_obj = User(
        username=user.username,
        email=user.email,
        password_hash=await asyncio.to_thread(hash_password, user.password),
    )
    db.add(user_obj)
    try:
        await db.commit()
    except IntegrityError:
        # Lost a race against a concurrent registration: the unique constraints
        # are the real guard, the checks above only give friendly errors.
        await db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")
    await db.refresh(user_obj)

    set_refresh_cookie(response, await start_session(db, user_obj.id))
    return TokenResponse(access_token=_access_token(user_obj))


@auth_router.post("/token", response_model=TokenResponse)
@limiter.limit(LOGIN_LIMIT)
async def token(
    request: Request,
    response: Response,
    creds: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    if "@" in creds.login:
        result = await db.execute(select(User).where(User.email == creds.login))
    else:
        result = await db.execute(select(User).where(User.username == creds.login))
    user = result.scalar_one_or_none()

    # argon2 is deliberately CPU-heavy; keep it off the event loop. A missing
    # user is verified against a dummy hash so timing does not reveal accounts.
    stored_hash = user.password_hash if user else None
    password_ok = await asyncio.to_thread(verify_password, creds.password, stored_hash)
    if not user or not password_ok:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if needs_rehash(user.password_hash):
        user.password_hash = await asyncio.to_thread(hash_password, creds.password)
        await db.commit()

    set_refresh_cookie(response, await start_session(db, user.id))
    return TokenResponse(access_token=_access_token(user))


@auth_router.post("/refresh", response_model=TokenResponse)
@limiter.limit(REFRESH_LIMIT)
async def refresh(
    request: Request, response: Response, db: AsyncSession = Depends(get_db)
):
    """Exchange the refresh cookie for a new access token (and rotate the cookie)."""
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if raw_token:
        try:
            user_id, new_token = await rotate_session(db, raw_token)
        except InvalidRefreshToken:
            pass
        else:
            user = await db.get(User, user_id)
            if user:
                set_refresh_cookie(response, new_token)
                return TokenResponse(access_token=_access_token(user))

    # The cookie is deliberately NOT cleared here: a rejected request may be the
    # losing side of a two-tab race, and clearing would also wipe the new cookie
    # the winning tab just received.
    raise HTTPException(status_code=401, detail="Invalid refresh token")


@auth_router.post("/logout", status_code=204)
async def logout(
    request: Request, response: Response, db: AsyncSession = Depends(get_db)
):
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if raw_token:
        await revoke_session(db, raw_token)
    clear_refresh_cookie(response)


@auth_router.get("/google/login")
async def login_google(request: Request):
    redirect_uri = request.url_for("auth_google_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


def _login_error(code: str) -> RedirectResponse:
    """Send the browser back to the login page with a machine-readable error."""
    return RedirectResponse(
        url=f"{settings.frontend_url}/login?{urlencode({'error': code})}"
    )


@auth_router.get("/google/callback")
async def auth_google_callback(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        token = await oauth.google.authorize_access_token(request)
        user_info = await oauth.google.userinfo(token=token)
    except OAuthError:
        # Consent denied, state mismatch (possible CSRF), expired flow, ...
        return _login_error("google_failed")

    if not user_info.get("email_verified"):
        return _login_error("email_not_verified")

    sub = user_info["sub"]
    email = user_info["email"]

    # Look the user up by the stable Google id, not by e-mail.
    user = (
        await db.execute(
            select(User).where(User.oauth_provider == "google", User.oauth_sub == sub)
        )
    ).scalar_one_or_none()

    if user is None:
        # Never attach a Google login to an existing account just because the
        # e-mail matches: whoever registered that e-mail first could be an attacker.
        if (await db.execute(select(User.id).where(User.email == email))).first():
            return _login_error("account_exists")

        user = User(
            username=await unique_username(
                db, user_info.get("name") or email.split("@")[0]
            ),
            email=email,
            is_oauth_user=True,
            oauth_provider="google",
            oauth_sub=sub,
        )
        db.add(user)
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()  # lost a race with a concurrent sign-in
            return _login_error("google_failed")
        await db.refresh(user)

    # No token in the URL: the browser gets a refresh cookie, and the frontend
    # exchanges it for an access token with POST /auth/refresh.
    response = RedirectResponse(url=f"{settings.frontend_url}/oauth/callback")
    set_refresh_cookie(response, await start_session(db, user.id))
    return response
