import hashlib

from sqlalchemy import select

from app.core.security import hash_password, needs_rehash, verify_password
from app.db.models import User

PASSWORD = "s3cret-pass"


def legacy_hash(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def test_hash_is_salted_argon2id():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first.startswith("$argon2id$")
    assert first != second  # random salt per hash


def test_verify_password_roundtrip():
    stored = hash_password(PASSWORD)
    assert verify_password(PASSWORD, stored)
    assert not verify_password("wrong-pass", stored)
    assert not needs_rehash(stored)


def test_legacy_sha256_still_verifies_and_is_flagged_for_upgrade():
    stored = legacy_hash(PASSWORD)
    assert verify_password(PASSWORD, stored)
    assert not verify_password("wrong-pass", stored)
    assert needs_rehash(stored)


def test_account_without_a_password_never_verifies():
    assert verify_password(PASSWORD, None) is False
    assert needs_rehash(None) is False


async def test_register_stores_an_argon2_hash(client, session_maker, user_payload):
    await client.post("/register", json=user_payload)

    async with session_maker() as session:
        user = (await session.execute(select(User))).scalar_one()
    assert user.password_hash.startswith("$argon2id$")


async def test_legacy_hash_is_upgraded_on_login(client, session_maker, user_payload):
    async with session_maker() as session:
        session.add(
            User(
                email=user_payload["email"],
                username=user_payload["username"],
                password_hash=legacy_hash(PASSWORD),
            )
        )
        await session.commit()

    creds = {"login": user_payload["email"], "password": PASSWORD}
    assert (await client.post("/token", json=creds)).status_code == 200

    async with session_maker() as session:
        user = (await session.execute(select(User))).scalar_one()
    assert user.password_hash.startswith("$argon2id$")

    # and logging in again with the new hash works too
    assert (await client.post("/token", json=creds)).status_code == 200


async def test_oauth_only_account_cannot_log_in_with_a_password(client, session_maker):
    async with session_maker() as session:
        session.add(
            User(
                email="g@example.com",
                username="goog",
                password_hash=None,
                is_oauth_user=True,
            )
        )
        await session.commit()

    resp = await client.post(
        "/token", json={"login": "g@example.com", "password": PASSWORD}
    )
    assert resp.status_code == 401
