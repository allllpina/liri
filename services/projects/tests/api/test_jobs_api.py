import pytest

from app.api.deps import get_job_queue
from app.core.exceptions import QueueUnavailableError
from app.main import app
from tests.helpers import (
    BOB,
    collaborator,
    create_board,
    create_page,
    create_project,
    create_task,
)


class RecordingQueue:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.enqueued: list[tuple[str, str]] = []

    async def enqueue(self, job_id: str, job_type: str) -> None:
        if self.fail:
            raise QueueUnavailableError("The job queue is unavailable, try again later")
        self.enqueued.append((job_id, job_type))


@pytest.fixture
def queue():
    """Replaces the Celery queue: these tests must not need Redis."""
    fake = RecordingQueue()
    app.dependency_overrides[get_job_queue] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_job_queue, None)


def test_create_job_answers_202_and_the_job_can_be_read(client, alice, queue):
    resp = client.post("/jobs", headers=alice, json={"type": "hello"})

    assert resp.status_code == 202
    body = resp.json()
    assert body["status"] == "queued"
    assert queue.enqueued == [(body["job_id"], "hello")]

    resp = client.get(f"/jobs/{body['job_id']}", headers=alice)
    assert resp.status_code == 200
    job = resp.json()
    assert job["id"] == body["job_id"]
    assert job["status"] == "queued"
    assert job["progress"] == 0
    assert "user_id" not in job and "file_key" not in job


def test_an_unknown_job_type_is_rejected(client, alice, queue):
    resp = client.post("/jobs", headers=alice, json={"type": "nope"})
    assert resp.status_code == 422


def test_a_job_for_a_project_requires_editor_access(client, alice, bob, queue):
    project = create_project(
        client, alice, collaborators=[collaborator(BOB, permission="viewer")]
    )

    resp = client.post(
        "/jobs", headers=bob, json={"type": "hello", "project_id": project["id"]}
    )
    assert resp.status_code == 403

    resp = client.post(
        "/jobs", headers=alice, json={"type": "hello", "project_id": project["id"]}
    )
    assert resp.status_code == 202


def test_another_user_cannot_read_the_job(client, alice, bob, queue):
    job_id = client.post("/jobs", headers=alice, json={"type": "hello"}).json()[
        "job_id"
    ]

    assert client.get(f"/jobs/{job_id}", headers=bob).status_code == 403
    assert client.get("/jobs/missing", headers=alice).status_code == 404


def test_a_dead_queue_gives_503_and_a_failed_job(client, alice, mongo_db):
    app.dependency_overrides[get_job_queue] = lambda: RecordingQueue(fail=True)
    try:
        resp = client.post("/jobs", headers=alice, json={"type": "hello"})
    finally:
        app.dependency_overrides.pop(get_job_queue, None)

    assert resp.status_code == 503
    stored = mongo_db["jobs"].find_one({})
    assert stored["status"] == "failed"


def test_the_jobs_input_is_never_sent_to_the_client(client, alice, mongo_db, queue):
    from datetime import UTC, datetime

    now = datetime.now(UTC)
    mongo_db["jobs"].insert_one(
        {
            "_id": "with-input",
            "type": "hello",
            "status": "succeeded",
            "user_id": 1,
            "input": {"snapshot": "PRIVATE-PROJECT-TEXT"},
            "created_at": now,
            "updated_at": now,
        }
    )

    resp = client.get("/jobs/with-input", headers=alice)

    assert resp.status_code == 200
    assert "input" not in resp.json()
    assert "PRIVATE-PROJECT-TEXT" not in resp.text


# --- prioritize: the API takes the snapshot, the worker only reads it ---


def doc_id(document: dict) -> str:
    return document.get("_id") or document["id"]


def project_with_tasks(client, headers, tasks, **project_extra):
    """A project with one page and one board holding `tasks` (kwargs of create_task)."""
    project = create_project(client, headers, **project_extra)
    page = create_page(client, headers, doc_id(project))
    board = create_board(client, headers, doc_id(page))
    created = [create_task(client, headers, doc_id(board), **t) for t in tasks]
    return doc_id(project), [doc_id(t) for t in created]


def start_prioritize(client, headers, project_id):
    return client.post(
        "/jobs", headers=headers, json={"type": "prioritize", "project_id": project_id}
    )


def test_prioritize_hands_the_worker_a_snapshot_of_the_project(
    client, alice, mongo_db, queue
):
    project_id, task_ids = project_with_tasks(
        client,
        alice,
        [{"name": "Fix login"}, {"name": "Write docs", "priority": "low"}],
    )

    resp = start_prioritize(client, alice, project_id)

    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    assert queue.enqueued == [(job_id, "prioritize")]
    stored = mongo_db["jobs"].find_one({"_id": job_id})
    tasks = stored["input"]["snapshot"]["pages"][0]["boards"][0]["tasks"]
    assert [(t["ref"], t["id"], t["name"]) for t in tasks] == [
        ("t1", task_ids[0], "Fix login"),
        ("t2", task_ids[1], "Write docs"),
    ]
    assert tasks[1]["priority"] == "low"  # a person's priority travels as context


def test_the_snapshot_holds_no_rates_and_the_client_never_sees_it(
    client, alice, mongo_db, queue
):
    paid = [collaborator(BOB, hourly_rate=777.77, role="designer")]
    project_id, _ = project_with_tasks(
        client, alice, [{"name": "Fix login"}], collaborators=paid
    )

    job_id = start_prioritize(client, alice, project_id).json()["job_id"]

    stored = str(mongo_db["jobs"].find_one({"_id": job_id})["input"])
    assert "777.77" not in stored and "hourly_rate" not in stored
    shown = client.get(f"/jobs/{job_id}", headers=alice)
    assert "input" not in shown.json() and "Fix login" not in shown.text


def test_a_viewer_cannot_start_prioritization(client, alice, bob, queue):
    viewer = [collaborator(BOB, permission="viewer")]
    project_id, _ = project_with_tasks(
        client, alice, [{"name": "Fix login"}], collaborators=viewer
    )

    assert start_prioritize(client, bob, project_id).status_code == 403
    assert queue.enqueued == []


def test_prioritize_without_a_project_is_a_bad_request(client, alice, queue):
    resp = client.post("/jobs", headers=alice, json={"type": "prioritize"})

    assert resp.status_code == 400
    assert queue.enqueued == []


@pytest.mark.parametrize(
    "tasks",
    [
        [],
        [{"name": "Done", "status": "complete"}, {"name": "Set", "priority": "high"}],
    ],
)
def test_prioritize_with_nothing_to_prioritize_is_a_bad_request(
    client, alice, queue, tasks
):
    project_id, _ = project_with_tasks(client, alice, tasks)

    resp = start_prioritize(client, alice, project_id)

    assert resp.status_code == 400
    assert "no tasks to prioritize" in resp.json()["detail"]
    assert queue.enqueued == []


def test_a_project_over_the_token_budget_answers_413(client, alice, queue, monkeypatch):
    monkeypatch.setattr("app.api.deps.settings.ai_input_max_tokens", 10)
    project_id, _ = project_with_tasks(client, alice, [{"name": "Fix login"}])

    resp = start_prioritize(client, alice, project_id)

    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"]
    assert queue.enqueued == []


# --- limits on AI jobs, end to end ---


def test_a_second_analysis_is_refused_while_the_first_is_running(client, alice, queue):
    project_id, _ = project_with_tasks(client, alice, [{"name": "Fix login"}])
    assert start_prioritize(client, alice, project_id).status_code == 202

    resp = start_prioritize(client, alice, project_id)

    assert resp.status_code == 429
    assert "already running" in resp.json()["detail"]
    assert len(queue.enqueued) == 1


def test_the_daily_limit_answers_429_with_the_reason(
    client, alice, mongo_db, queue, monkeypatch
):
    monkeypatch.setattr("app.api.deps.settings.ai_jobs_per_user_per_day", 1)
    project_id, _ = project_with_tasks(client, alice, [{"name": "Fix login"}])
    first = start_prioritize(client, alice, project_id).json()["job_id"]
    mongo_db["jobs"].update_one({"_id": first}, {"$set": {"status": "succeeded"}})

    resp = start_prioritize(client, alice, project_id)

    assert resp.status_code == 429
    assert "all 1 AI analyses for today" in resp.json()["detail"]
