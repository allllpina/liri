import re
from datetime import timedelta

from sqlalchemy import select

from app.core.security import hash_refresh_token
from app.db.models import RefreshToken, User, utcnow
from app.services import sessions


def token_from(resp) -> str:
    match = re.search(r"refresh_token=([^;]+)", resp.headers["set-cookie"])
    assert match, "no refresh_token cookie in the response"
    return match.group(1)


async def refresh_with(client, token: str):
    return await client.post("/refresh", headers={"Cookie": f"refresh_token={token}"})


async def test_login_sets_a_hardened_refresh_cookie(client, user_payload):
    await client.post("/register", json=user_payload)

    resp = await client.post(
        "/token",
        json={"login": user_payload["email"], "password": user_payload["password"]},
    )

    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert resp.json()["token_type"] == "bearer"


async def test_refresh_rotates_the_token_and_returns_a_working_access_token(
    client, user_payload
):
    first = token_from(await client.post("/register", json=user_payload))

    resp = await refresh_with(client, first)
    assert resp.status_code == 200
    assert token_from(resp) != first

    me = await client.get(
        "/get_current_user",
        headers={"Authorization": f"Bearer {resp.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == user_payload["email"]


async def test_refresh_without_a_cookie_returns_401(client):
    assert (await client.post("/refresh")).status_code == 401


async def test_replay_inside_the_grace_window_is_rejected_but_keeps_the_session(
    client, user_payload
):
    first = token_from(await client.post("/register", json=user_payload))
    second = token_from(await refresh_with(client, first))

    assert (await refresh_with(client, first)).status_code == 401
    assert (await refresh_with(client, second)).status_code == 200  # still alive


async def test_replay_after_the_grace_window_revokes_the_whole_session(
    client, user_payload, monkeypatch
):
    monkeypatch.setattr(sessions, "REUSE_GRACE", timedelta(0))
    first = token_from(await client.post("/register", json=user_payload))
    second = token_from(await refresh_with(client, first))

    assert (await refresh_with(client, first)).status_code == 401  # stolen token
    assert (await refresh_with(client, second)).status_code == 401  # family is dead


async def test_logout_revokes_the_session_and_clears_the_cookie(client, user_payload):
    first = token_from(await client.post("/register", json=user_payload))

    resp = await client.post("/logout", headers={"Cookie": f"refresh_token={first}"})

    assert resp.status_code == 204
    assert "max-age=0" in resp.headers["set-cookie"].lower()
    assert (await refresh_with(client, first)).status_code == 401


async def test_expired_refresh_token_is_rejected(client, session_maker, user_payload):
    await client.post("/register", json=user_payload)
    async with session_maker() as session:
        user = (await session.execute(select(User))).scalar_one()
        session.add(
            RefreshToken(
                user_id=user.id,
                family_id="expired-family",
                token_hash=hash_refresh_token("expired-token"),
                expires_at=utcnow() - timedelta(minutes=1),
            )
        )
        await session.commit()

    assert (await refresh_with(client, "expired-token")).status_code == 401
