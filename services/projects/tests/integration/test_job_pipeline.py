"""The whole job pipeline with nothing replaced except the AI (there is none yet):

    POST /jobs -> Redis queue -> Celery worker -> MongoDB -> Redis pub/sub
               -> the API's subscriber -> the user's WebSocket

The worker runs inside the test process (celery.contrib.testing), against the
same Redis and MongoDB as the API. Needs Redis: see tests/conftest.py.
"""

import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import boto3
import pytest
from celery.contrib.testing.worker import start_worker
from moto import mock_aws

from app.ai.llm import LLMRateLimitError
from app.ai.planning import (
    BoardOutline,
    BoardTasks,
    OutlineAnswer,
    PageOutline,
    TaskAnswer,
    TasksAnswer,
)
from app.ai.prioritization import PrioritizationAnswer, PriorityItem
from app.ai.requirements import RequirementItem, RequirementsAnswer
from app.api.deps import get_file_store
from app.jobs import hello as hello_module
from app.jobs import tasks as tasks_module
from app.jobs.celery_app import celery_app
from app.jobs.tasks import reap_stuck_jobs_task
from app.main import app
from app.realtime.pubsub import EVENTS_CHANNEL
from app.storage.s3 import ObjectStorage
from tests.api.test_jobs_api import project_with_tasks
from tests.fakes import FakeLLM
from tests.helpers import ALICE, make_token


@pytest.fixture
def worker(redis_client):
    """A real Celery worker, started once the queue is empty."""
    redis_client.flushdb()  # leftovers of an earlier run must not reach this test
    with start_worker(
        celery_app,
        pool="solo",  # one task at a time, in a thread of this process
        concurrency=1,
        perform_ping_check=False,
        loglevel="WARNING",
    ):
        yield


@pytest.fixture(autouse=True)
def api_is_listening(redis_client):
    """The API subscribes to Redis in the background; an event published before
    that would be lost, so every test here waits for the subscription."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if redis_client.pubsub_numsub(EVENTS_CHANNEL)[0][1] >= 1:
            return
        time.sleep(0.05)
    pytest.fail("The API did not subscribe to the Redis events channel")


def read_until_finished(ws) -> list[dict]:
    """Collects job_updated messages until the job succeeds or fails."""
    messages = []
    while True:
        message = ws.receive_json()  # pytest-timeout stops a test that waits forever
        messages.append(message)
        if message["status"] in ("succeeded", "failed"):
            return messages


@contextmanager
def user_socket(client):
    """The signed-in user's WebSocket, past the handshake."""
    with client.websocket_connect("/ws/user") as ws:
        ws.send_json({"type": "auth", "token": make_token(ALICE)})
        assert ws.receive_json() == {"type": "ready"}
        yield ws


def test_a_job_travels_from_the_api_through_the_worker_to_the_browser(
    client, alice, worker, monkeypatch
):
    # The worker runs in this process, so patching the delay is enough.
    monkeypatch.setattr(hello_module, "STEP_DELAY", 0.05)

    with user_socket(client) as ws:
        response = client.post("/jobs", headers=alice, json={"type": "hello"})
        assert response.status_code == 202
        job_id = response.json()["job_id"]

        messages = read_until_finished(ws)

    # The browser saw the whole life of the job, in order.
    assert [(m["status"], m["progress"]) for m in messages] == [
        ("running", 0),
        ("running", 25),
        ("running", 50),
        ("running", 75),
        ("succeeded", 100),
    ]
    assert {m["job_id"] for m in messages} == {job_id}
    assert all(m["type"] == "job_updated" and "user_id" not in m for m in messages)

    # And the API tells the same story when asked directly.
    job = client.get(f"/jobs/{job_id}", headers=alice).json()
    assert job["status"] == "succeeded"
    assert job["progress"] == 100
    assert job_id in job["result"]["message"]
    assert job["finished_at"] is not None


def test_a_job_that_a_dead_worker_left_behind_is_closed_and_announced(
    client, alice, mongo_db
):
    long_ago = datetime.now(UTC) - timedelta(hours=1)
    mongo_db["jobs"].insert_one(
        {
            "_id": "orphan",
            "type": "hello",
            "status": "running",  # its worker died: nothing ever updates it again
            "user_id": ALICE,
            "project_id": None,
            "progress": 40,
            "tokens": {"input": 0, "output": 0},
            "created_at": long_ago,
            "updated_at": long_ago,
        }
    )

    with user_socket(client) as ws:
        # The scheduled task, run here once instead of waiting for Celery beat.
        assert reap_stuck_jobs_task.apply().get() == 1
        messages = read_until_finished(ws)

    assert [(m["job_id"], m["status"]) for m in messages] == [("orphan", "failed")]
    assert "interrupted" in messages[0]["error"]

    job = client.get("/jobs/orphan", headers=alice).json()
    assert job["status"] == "failed"
    assert job["error"] == messages[0]["error"]


def worker_uses(monkeypatch, llm):
    """The worker runs in this process, so replacing the factory is enough."""
    monkeypatch.setattr(tasks_module, "create_llm", lambda settings: llm)


def test_prioritization_travels_from_the_api_through_the_worker_to_a_proposal(
    client, alice, worker, monkeypatch
):
    project_id, (fix, docs, release) = project_with_tasks(
        client,
        alice,
        [
            {"name": "Fix login"},
            {"name": "Write docs"},
            {"name": "Release", "priority": "high"},
        ],
    )
    items = [PriorityItem(ref="t1", priority="high", reason="Blocks users")]
    items.append(PriorityItem(ref="t2", priority="low", reason="Can wait"))
    llm = FakeLLM([PrioritizationAnswer(items=items)])
    worker_uses(monkeypatch, llm)

    with user_socket(client) as ws:
        response = client.post(
            "/jobs",
            headers=alice,
            json={"type": "prioritize", "project_id": project_id},
        )
        assert response.status_code == 202
        job_id = response.json()["job_id"]
        messages = read_until_finished(ws)

    assert [(m["status"], m["progress"]) for m in messages] == [
        ("running", 0),
        ("running", 10),
        ("running", 20),
        ("running", 70),
        ("running", 90),
        ("succeeded", 100),
    ]
    job = client.get(f"/jobs/{job_id}", headers=alice).json()
    assert job["status"] == "succeeded"
    assert job["tokens"] == {"input": 10, "output": 5}
    assert "input" not in job
    # The proposal speaks in real task ids, and leaves the person's priority alone.
    proposal = job["result"]
    assert proposal["kind"] == "prioritization"

    assert [
        (i["task_id"], i["task_name"], i["priority"]) for i in proposal["items"]
    ] == [
        (fix, "Fix login", "high"),
        (docs, "Write docs", "low"),
    ]
    assert release not in {i["task_id"] for i in proposal["items"]}
    # The model saw the project text, but no real id.
    prompt = llm.calls[0]["user"]
    assert "Fix login" in prompt and fix not in prompt and project_id not in prompt


def test_a_busy_model_fails_the_job_with_a_message_for_the_user(
    client, alice, worker, monkeypatch
):
    project_id, _ = project_with_tasks(client, alice, [{"name": "Fix login"}])
    worker_uses(monkeypatch, FakeLLM([LLMRateLimitError("slow", retry_after=30)]))

    with user_socket(client) as ws:
        job_id = client.post(
            "/jobs",
            headers=alice,
            json={"type": "prioritize", "project_id": project_id},
        ).json()["job_id"]
        messages = read_until_finished(ws)

    assert messages[-1]["status"] == "failed"
    assert "busy right now" in messages[-1]["error"]
    job = client.get(f"/jobs/{job_id}", headers=alice).json()
    assert job["status"] == "failed" and job["result"] is None
    assert job["error"] == messages[-1]["error"]


def test_an_uploaded_document_reaches_the_worker_and_is_read(
    client, alice, worker, monkeypatch
):
    with mock_aws():  # one in-memory S3 for the API and the worker thread
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket="docs-test")
        storage = ObjectStorage(s3, "docs-test")
        app.dependency_overrides[get_file_store] = lambda: storage
        monkeypatch.setattr(
            tasks_module.ObjectStorage, "from_settings", lambda settings: storage
        )
        item = RequirementItem(text="Мати ціль", lines=[1])
        board = BoardOutline(name="Дошка", requirements=["r1"])
        outline = OutlineAnswer(
            project_name="Проєкт",
            project_description="",
            pages=[PageOutline(name="Сторінка", boards=[board])],
        )
        task = TaskAnswer(name="Ціль", description="", tags=[], requirements=["r1"])
        tasks = TasksAnswer(boards=[BoardTasks(board="b1", tasks=[task])])
        llm = FakeLLM([RequirementsAnswer(requirements=[item]), outline, tasks])
        monkeypatch.setattr(tasks_module, "create_document_llm", lambda settings: llm)
        try:
            with user_socket(client) as ws:
                response = client.post(
                    "/documents",
                    headers=alice,
                    files={"file": ("plan.md", "# Ціль".encode(), "text/markdown")},
                )
                messages = read_until_finished(ws)
        finally:
            app.dependency_overrides.pop(get_file_store, None)

    assert messages[-1]["status"] == "succeeded"
    job = client.get(f"/jobs/{response.json()['job_id']}", headers=alice).json()
    assert job["result"]["preview"] == "# Ціль"
    assert job["result"]["requirements"][0]["quote"] == "# Ціль"
    assert job["tokens"] == {"input": 30, "output": 15}
    assert job["result"]["plan"]["pages"][0]["boards"][0]["name"] == "Дошка"
    assert job["result"]["uncovered_requirement_ids"] == []
