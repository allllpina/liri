from urllib.parse import parse_qs, urlparse

from authlib.integrations.starlette_client import OAuthError
from sqlalchemy import func, select

from app.api.routers import auth as auth_module
from app.db.models import User


def fake_google(monkeypatch, userinfo=None, error=None):
    """Replace the two calls the callback makes to Google."""

    async def authorize_access_token(request):
        if error:
            raise error
        return {}

    async def get_userinfo(token=None):
        return userinfo

    google = auth_module.oauth.google
    monkeypatch.setattr(google, "authorize_access_token", authorize_access_token)
    monkeypatch.setattr(google, "userinfo", get_userinfo)


def google_user(**overrides) -> dict:
    return {
        "sub": "google-sub-1",
        "email": "g@example.com",
        "name": "Goog User",
        "email_verified": True,
        **overrides,
    }


async def callback(client):
    return await client.get("/google/callback", follow_redirects=False)


def error_code(resp) -> str:
    return parse_qs(urlparse(resp.headers["location"]).query)["error"][0]


async def count_users(session_maker) -> int:
    async with session_maker() as session:
        return (await session.execute(select(func.count(User.id)))).scalar_one()


async def test_new_google_user_gets_a_cookie_and_no_token_in_the_url(
    client, monkeypatch, session_maker
):
    fake_google(monkeypatch, google_user())

    resp = await callback(client)

    assert resp.status_code in (302, 307)
    assert resp.headers["location"].endswith("/oauth/callback")
    assert "token" not in resp.headers["location"]
    assert "refresh_token=" in resp.headers["set-cookie"]
    assert await count_users(session_maker) == 1


async def test_returning_google_user_is_not_duplicated(
    client, monkeypatch, session_maker
):
    fake_google(monkeypatch, google_user())

    await callback(client)
    resp = await callback(client)

    assert resp.headers["location"].endswith("/oauth/callback")
    assert await count_users(session_maker) == 1


async def test_unverified_google_email_is_rejected(client, monkeypatch, session_maker):
    fake_google(monkeypatch, google_user(email_verified=False))

    resp = await callback(client)

    assert error_code(resp) == "email_not_verified"
    assert "set-cookie" not in resp.headers
    assert await count_users(session_maker) == 0


async def test_google_does_not_take_over_an_existing_password_account(
    client, monkeypatch, session_maker, user_payload
):
    await client.post("/register", json=user_payload)
    fake_google(monkeypatch, google_user(email=user_payload["email"]))

    resp = await callback(client)

    assert error_code(resp) == "account_exists"
    assert "set-cookie" not in resp.headers
    async with session_maker() as session:
        user = (await session.execute(select(User))).scalar_one()
    assert user.is_oauth_user is False
    assert user.oauth_sub is None


async def test_oauth_error_redirects_back_with_an_error_code(client, monkeypatch):
    fake_google(monkeypatch, error=OAuthError(error="access_denied"))

    resp = await callback(client)

    assert error_code(resp) == "google_failed"
    assert "set-cookie" not in resp.headers
