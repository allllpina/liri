import pytest
from sqlalchemy.exc import IntegrityError

from app.api.routers.auth import unique_username
from app.db.models import User


def make_user(username: str, email: str) -> User:
    return User(email=email, username=username)


async def test_unique_username_appends_a_suffix_when_taken(session_maker):
    async with session_maker() as session:
        session.add_all([make_user("Alice", "a@example.com")])
        await session.commit()

        assert await unique_username(session, "Alice") == "Alice-2"
        assert await unique_username(session, "Bob") == "Bob"


async def test_unique_username_respects_the_length_limit(session_maker):
    async with session_maker() as session:
        long_name = "x" * 60
        assert len(await unique_username(session, long_name)) == 50


async def test_database_rejects_duplicate_usernames(session_maker):
    async with session_maker() as session:
        session.add_all(
            [make_user("same", "1@example.com"), make_user("same", "2@example.com")]
        )
        with pytest.raises(IntegrityError):
            await session.commit()
