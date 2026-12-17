import asyncio
import json

from app.realtime.hub import WSHub, user_room
from app.realtime.subscriber import dispatch_event
from tests.helpers import FakeSocket

JOB_EVENT = {
    "type": "job_updated",
    "job_id": "j1",
    "user_id": 7,
    "project_id": "p1",
    "status": "running",
    "progress": 40,
    "error": None,
}


def hub_with_users(**sockets_by_user) -> WSHub:
    hub = WSHub()
    for user_id, socket in sockets_by_user.items():
        hub.active_connections[user_room(int(user_id.removeprefix("u")))] = [socket]
    return hub


def test_a_job_event_reaches_only_the_user_who_owns_the_job():
    owner, other = FakeSocket(), FakeSocket()
    hub = hub_with_users(u7=owner, u8=other)

    asyncio.run(dispatch_event(hub, json.dumps(JOB_EVENT)))

    assert owner.received == [
        {
            "type": "job_updated",
            "job_id": "j1",
            "status": "running",
            "progress": 40,
            "project_id": "p1",
            "error": None,
        }
    ]
    assert other.received == []


def test_the_client_message_does_not_carry_the_user_id():
    socket = FakeSocket()
    asyncio.run(dispatch_event(hub_with_users(u7=socket), json.dumps(JOB_EVENT)))
    assert "user_id" not in socket.received[0]


def test_garbage_in_the_channel_is_ignored():
    socket = FakeSocket()
    hub = hub_with_users(u7=socket)

    for raw in (
        b"not json",
        json.dumps([1, 2]),  # not an object
        json.dumps({"no": "type"}),
        json.dumps({"type": "something_else", "user_id": 7}),
        json.dumps({**JOB_EVENT, "user_id": None}),  # no owner
        json.dumps({**JOB_EVENT, "user_id": "7"}),  # wrong type
        json.dumps({**JOB_EVENT, "progress": None}),  # fails the message schema
    ):
        asyncio.run(dispatch_event(hub, raw))  # must never raise

    assert socket.received == []


def test_an_event_for_a_user_who_is_not_connected_is_dropped_quietly():
    asyncio.run(dispatch_event(WSHub(), json.dumps(JOB_EVENT)))  # must not raise
