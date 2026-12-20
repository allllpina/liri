import asyncio

import pytest

from app.core.exceptions import QueueUnavailableError
from app.db.models import JobDocument
from app.schemas.jobs import JobCreate
from app.services.exceptions import NotFoundError, PermissionDeniedError
from app.services.job_service import JobService


class FakeJobRepo:
    def __init__(self):
        self.jobs: dict[str, dict] = {}

    async def create(self, data: dict) -> JobDocument:
        self.jobs[data["_id"]] = dict(data)
        return JobDocument.model_validate(data)

    async def get_by_id(self, job_id: str):
        data = self.jobs.get(job_id)
        return JobDocument.model_validate(data) if data else None

    async def update(self, job_id: str, update_data: dict) -> bool:
        self.jobs[job_id].update(update_data)
        return True


class FakeAccessRepo:
    def __init__(self, roles: dict[tuple[str, int], str]):
        self.roles = roles

    async def get_role(self, project_id: str, user_id: int):
        return self.roles.get((project_id, user_id))


class FakeQueue:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.enqueued: list[tuple[str, str]] = []

    async def enqueue(self, job_id: str, job_type: str) -> None:
        if self.fail:
            raise QueueUnavailableError("down")
        self.enqueued.append((job_id, job_type))


def make_service(roles=None, queue=None):
    repo = FakeJobRepo()
    queue = queue or FakeQueue()
    service = JobService(repo, FakeAccessRepo(roles or {}), queue)
    return service, repo, queue


def test_create_job_stores_it_as_queued_and_enqueues_it():
    service, repo, queue = make_service()

    job = asyncio.run(service.create_job(JobCreate(type="hello"), user_id=1))

    assert job.status == "queued"
    assert job.user_id == 1
    assert repo.jobs[job.id]["status"] == "queued"
    assert queue.enqueued == [(job.id, "hello")]


def test_a_job_for_a_project_needs_the_editor_role():
    service, _, queue = make_service(roles={("p1", 1): "viewer"})

    with pytest.raises(PermissionDeniedError):
        asyncio.run(service.create_job(JobCreate(type="hello", project_id="p1"), 1))
    assert queue.enqueued == []


def test_an_editor_can_create_a_job_for_a_project():
    service, _, queue = make_service(roles={("p1", 1): "editor"})

    job = asyncio.run(service.create_job(JobCreate(type="hello", project_id="p1"), 1))

    assert job.project_id == "p1"
    assert len(queue.enqueued) == 1


def test_when_the_queue_is_down_the_job_is_marked_failed():
    service, repo, _ = make_service(queue=FakeQueue(fail=True))

    with pytest.raises(QueueUnavailableError):
        asyncio.run(service.create_job(JobCreate(type="hello"), user_id=1))

    (stored,) = repo.jobs.values()
    assert stored["status"] == "failed"
    assert stored["error"]
    assert stored["finished_at"] is not None


def test_only_the_creator_can_read_a_job():
    service, _, _ = make_service()
    job = asyncio.run(service.create_job(JobCreate(type="hello"), user_id=1))

    assert asyncio.run(service.get_job(job.id, user_id=1)).id == job.id
    with pytest.raises(PermissionDeniedError):
        asyncio.run(service.get_job(job.id, user_id=2))


def test_an_unknown_job_is_not_found():
    service, _, _ = make_service()
    with pytest.raises(NotFoundError):
        asyncio.run(service.get_job("missing", user_id=1))


def test_a_jobs_input_is_stored_with_it():
    service, repo, _ = make_service()

    job = asyncio.run(
        service.create_job(JobCreate(type="hello"), 1, job_input={"snapshot": {"a": 1}})
    )

    assert repo.jobs[job.id]["input"] == {"snapshot": {"a": 1}}
    assert job.input == {"snapshot": {"a": 1}}


def test_a_job_has_no_input_unless_given_one():
    service, _, _ = make_service()

    job = asyncio.run(service.create_job(JobCreate(type="hello"), 1))

    assert job.input is None
