import asyncio
import json

from redis.exceptions import ConnectionError as RedisConnectionError

from app.realtime.pubsub import EVENTS_CHANNEL, publish_event


class FakeRedis:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.published: list[tuple[str, str]] = []

    async def publish(self, channel: str, message: str) -> None:
        if self.error:
            raise self.error
        self.published.append((channel, message))


def test_publish_event_sends_json_to_the_events_channel():
    redis = FakeRedis()
    asyncio.run(publish_event(redis, {"type": "job_updated", "job_id": "j1"}))

    ((channel, message),) = redis.published
    assert channel == EVENTS_CHANNEL
    assert json.loads(message) == {"type": "job_updated", "job_id": "j1"}


def test_a_redis_failure_never_propagates():
    redis = FakeRedis(error=RedisConnectionError("down"))
    asyncio.run(publish_event(redis, {"type": "job_updated"}))  # must not raise
