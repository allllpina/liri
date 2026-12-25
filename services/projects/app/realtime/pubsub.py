import json
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

# One channel for every event; the subscriber (the API) decides who receives what.
EVENTS_CHANNEL = "liri:events"


async def publish_event(redis: Redis, event: dict) -> None:
    """Announces an event to every API instance. Best effort: never raises.

    The job's state is already saved when this is called, so a Redis hiccup
    must not turn a finished job into a failed one: the client can still poll
    GET /jobs/{id}.
    """
    try:
        await redis.publish(EVENTS_CHANNEL, json.dumps(event))
    except RedisError:
        logger.warning(
            "Could not publish %r to Redis", event.get("type"), exc_info=True
        )
