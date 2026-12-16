from app.core.limiter import limiter


async def test_login_is_rate_limited(client):
    limiter.enabled = True
    limiter.reset()

    creds = {"login": "nobody@example.com", "password": "whatever1"}
    statuses = [
        (await client.post("/token", json=creds)).status_code for _ in range(11)
    ]

    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429
