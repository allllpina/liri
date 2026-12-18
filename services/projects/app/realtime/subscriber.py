"""Receives the events that other processes (the worker) publish to Redis and
hands them to the WebSocket hub. Every API instance runs one of these, so each
delivers to its own connections."""

import asyncio
import json
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.realtime.hub import WSHub, user_room
from app.realtime.pubsub import EVENTS_CHANNEL

logger = logging.getLogger(__name__)

RETRY_DELAYS = (1, 2, 5, 10, 30)  # seconds; the last one repeats


async def dispatch_event(hub: WSHub, raw: str | bytes) -> None:
    """Turns one Redis message into a WebSocket message for the right room."""
    try:
        event = json.loads(raw)
        kind = event["type"]
    except (ValueError, KeyError, TypeError):
        logger.warning("Ignoring a malformed event from Redis: %r", raw)
        return

    if kind == "job_updated":
        user_id = event.get("user_id")
        if not isinstance(user_id, int):
            logger.warning("Ignoring a job_updated event without a user: %r", raw)
            return
        # Only the user who started the job hears about it.
        message = {
            "type": "job_updated",
            "job_id": event.get("job_id"),
            "status": event.get("status"),
            "progress": event.get("progress"),
            "project_id": event.get("project_id"),
            "error": event.get("error"),
        }
        await hub.broadcast(user_room(user_id), message)
    else:
        logger.warning("Ignoring an event of an unknown type: %r", kind)


async def listen_for_events(redis_url: str, hub: WSHub) -> None:
    """Runs until cancelled. If Redis goes away it waits and reconnects: the API
    keeps working without live updates in the meantime (clients can poll)."""
    failures = 0
    while True:
        redis = Redis.from_url(redis_url)
        try:
            async with redis.pubsub() as pubsub:
                await pubsub.subscribe(EVENTS_CHANNEL)
                failures = 0
                logger.info("Subscribed to %s", EVENTS_CHANNEL)
                async for message in pubsub.listen():
                    if message["type"] == "message":
                        await dispatch_event(hub, message["data"])
        except RedisError as err:
            delay = RETRY_DELAYS[min(failures, len(RETRY_DELAYS) - 1)]
            failures += 1
            logger.warning(
                "Lost the Redis subscription (%s), retrying in %ss", err, delay
            )
            await asyncio.sleep(delay)
        finally:
            await redis.aclose()
