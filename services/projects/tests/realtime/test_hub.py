import asyncio
import time

from app.realtime import hub as hub_module
from app.realtime.hub import WSHub
from tests.helpers import FakeSocket

EVENT = {"operation": "create", "category": "pages", "content": {"name": "P"}}


def room_with(*sockets) -> WSHub:
    hub = WSHub()
    hub.active_connections["room"] = list(sockets)
    return hub


def test_a_dead_connection_neither_raises_nor_blocks_the_others():
    dead, alive = FakeSocket(fail=True), FakeSocket()
    hub = room_with(dead, alive)

    asyncio.run(hub.broadcast("room", EVENT))

    assert alive.received == [EVENT]
    assert hub.active_connections["room"] == [alive]  # the dead one was dropped


def test_a_slow_connection_cannot_hold_the_request_up(monkeypatch):
    monkeypatch.setattr(hub_module, "SEND_TIMEOUT", 0.05)
    slow, fast = FakeSocket(delay=5.0), FakeSocket()
    hub = room_with(slow, fast)

    started = time.monotonic()
    asyncio.run(hub.broadcast("room", EVENT))

    assert time.monotonic() - started < 1.0
    assert fast.received == [EVENT]
    assert hub.active_connections["room"] == [fast]


def test_a_malformed_event_is_refused_without_raising():
    alive = FakeSocket()
    hub = room_with(alive)

    asyncio.run(hub.broadcast("room", {"operation": "explode"}))

    assert alive.received == []


def test_broadcasting_to_an_empty_room_is_a_no_op():
    asyncio.run(WSHub().broadcast("nobody", EVENT))


def test_a_job_update_is_a_valid_hub_message():
    socket = FakeSocket()
    hub = room_with(socket)
    event = {"type": "job_updated", "job_id": "j1", "status": "running", "progress": 5}

    asyncio.run(hub.broadcast("room", event))

    assert socket.received == [{**event, "project_id": None, "error": None}]
