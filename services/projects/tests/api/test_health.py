from app.db.mongo import get_database


def test_health_is_always_ok(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_when_mongo_answers(client):
    resp = client.get("/ready")
    assert resp.status_code == 200
    assert resp.json()["checks"] == {"mongo": "ok"}


def test_not_ready_when_mongo_does_not_answer(client):
    class BrokenDb:
        async def command(self, *args, **kwargs):
            raise ConnectionError("mongo is down")

    client.app.dependency_overrides[get_database] = lambda: BrokenDb()
    try:
        resp = client.get("/ready")
    finally:
        client.app.dependency_overrides.clear()

    assert resp.status_code == 503
    assert (
        client.get("/health").status_code == 200
    )  # liveness does not depend on the database
