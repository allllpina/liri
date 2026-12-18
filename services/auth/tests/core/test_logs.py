import json
import logging

from app.core.logging import JsonFormatter


def test_the_formatter_writes_one_json_object_with_the_request_id():
    record = logging.LogRecord(
        "app.x", logging.INFO, __file__, 1, "hello %s", ("world",), None
    )
    record.request_id = "abc"
    record.fields = {"status": 200}

    entry = json.loads(JsonFormatter().format(record))

    assert entry["message"] == "hello world"
    assert (entry["level"], entry["request_id"], entry["status"]) == (
        "INFO",
        "abc",
        200,
    )


async def test_the_request_id_is_echoed_and_stamped_on_the_request_log(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.request"):
        resp = await client.get(
            "/users/me?token=secret-value", headers={"X-Request-ID": "req-123"}
        )

    assert resp.headers["X-Request-ID"] == "req-123"
    record = next(r for r in caplog.records if r.name == "app.request")
    assert record.request_id == "req-123"
    assert record.fields["path"] == "/users/me"
    assert "secret-value" not in json.dumps(record.fields)  # never the query string


async def test_a_request_without_an_id_gets_one(client):
    resp = await client.get("/health")
    assert len(resp.headers["X-Request-ID"]) == 32
