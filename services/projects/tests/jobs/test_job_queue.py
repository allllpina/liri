import asyncio

import pytest
from kombu.exceptions import OperationalError

from app.core.exceptions import QueueUnavailableError
from app.jobs.queue import CeleryJobQueue


class FakeCelery:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.sent: list[tuple[str, list]] = []

    def send_task(self, name: str, args: list):
        if self.error:
            raise self.error
        self.sent.append((name, args))


def test_enqueue_sends_the_task_by_name():
    app = FakeCelery()
    asyncio.run(CeleryJobQueue(app).enqueue("job-1", "hello"))
    assert app.sent == [("jobs.hello", ["job-1"])]


def test_a_broker_failure_becomes_queue_unavailable():
    queue = CeleryJobQueue(FakeCelery(error=OperationalError("connection refused")))
    with pytest.raises(QueueUnavailableError):
        asyncio.run(queue.enqueue("job-1", "hello"))
