import pytest

from app.api.deps import get_job_queue
from app.core.exceptions import QueueUnavailableError
from app.main import app
from tests.helpers import BOB, collaborator, create_project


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
