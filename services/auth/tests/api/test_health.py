from app.db.session import get_db
from app.main import app


async def test_health_and_ready(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/ready")).status_code == 200


async def test_not_ready_when_the_database_fails(client):
    class BrokenSession:
        async def execute(self, *args, **kwargs):
            raise ConnectionError("db is down")

    async def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = (
        broken_db  # the fixture clears overrides at teardown
    )

    assert (await client.get("/ready")).status_code == 503
