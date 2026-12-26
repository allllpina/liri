import asyncio
from datetime import UTC, datetime, timedelta
from typing import get_args

import pytest

from app.core.documents import MAX_DOCUMENT_BYTES
from app.core.exceptions import QueueUnavailableError, StorageUnavailableError
from app.db.models import JobDocument, JobType
from app.schemas.jobs import JobCreate
from app.services.exceptions import (
    BusinessLogicError,
    InputTooLargeError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
)
from app.services.job_service import (
    AI_JOBS,
    JOB_ROLES,
    PROJECT_JOBS,
    AiJobLimits,
    JobService,
)
from tests.schemas.test_snapshot import snapshot, task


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

    async def count_since(self, *, types, since, user_id=None) -> int:
        return sum(
            1
            for job in self.jobs.values()
            if job["type"] in types
            and job["created_at"] >= since
            and (user_id is None or job["user_id"] == user_id)
        )

    async def has_active(self, *, types, user_id) -> bool:
        return any(
            job["user_id"] == user_id
            and job["type"] in types
            and job["status"] in ("queued", "running")
            for job in self.jobs.values()
        )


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


class FakeFiles:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put(self, key: str, data: bytes, content_type: str) -> None:
        if self.error:
            raise self.error
        self.objects[key] = (data, content_type)


class FakeSnapshots:
    """Takes the snapshot of a project that has the given tasks."""

    def __init__(self, tasks=None, error: Exception | None = None):
        tasks = [task("a"), task("b")] if tasks is None else tasks
        self.snapshot = snapshot(tasks)
        self.error = error
        self.calls: list[str] = []

    async def build(self, project_id: str):
        self.calls.append(project_id)
        if self.error:
            raise self.error
        return self.snapshot


def make_service(roles=None, queue=None, snapshots=None, limits=None):
    repo = FakeJobRepo()
    queue = queue or FakeQueue()
    snapshots = snapshots or FakeSnapshots()
    service = JobService(
        repo,
        FakeAccessRepo(roles or {}),
        queue,
        snapshots,
        FakeFiles(),
        limits=limits or AiJobLimits(),
    )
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


def prioritize(project_id="p1"):
    return JobCreate(type="prioritize", project_id=project_id)


def test_a_prioritize_job_carries_a_snapshot_of_the_project_as_its_input():
    snapshots = FakeSnapshots()
    service, repo, queue = make_service(
        roles={("p1", 1): "editor"}, snapshots=snapshots
    )

    job = asyncio.run(service.create_job(prioritize(), 1))

    assert snapshots.calls == ["p1"]
    assert job.input == {"snapshot": snapshots.snapshot.model_dump()}
    assert repo.jobs[job.id]["input"] == job.input
    assert queue.enqueued == [(job.id, "prioritize")]


def test_a_prioritize_job_needs_a_project():
    snapshots = FakeSnapshots()
    service, repo, queue = make_service(snapshots=snapshots)

    with pytest.raises(BusinessLogicError, match="needs a project_id"):
        asyncio.run(service.create_job(JobCreate(type="prioritize"), 1))

    assert repo.jobs == {} and queue.enqueued == [] and snapshots.calls == []


def test_a_viewer_cannot_prioritize_and_the_project_is_not_even_read():
    snapshots = FakeSnapshots()
    service, repo, _ = make_service(roles={("p1", 1): "viewer"}, snapshots=snapshots)

    with pytest.raises(PermissionDeniedError):
        asyncio.run(service.create_job(prioritize(), 1))

    assert snapshots.calls == [] and repo.jobs == {}


def test_a_stranger_cannot_prioritize():
    service, _, _ = make_service()

    with pytest.raises(PermissionDeniedError):
        asyncio.run(service.create_job(prioritize(), 1))


def test_nothing_to_prioritize_is_refused_and_nothing_is_queued():
    finished = [task("a", priority="high"), task("b", status="complete")]
    service, repo, queue = make_service(
        roles={("p1", 1): "editor"}, snapshots=FakeSnapshots(finished)
    )

    with pytest.raises(BusinessLogicError, match="no tasks to prioritize"):
        asyncio.run(service.create_job(prioritize(), 1))

    assert repo.jobs == {} and queue.enqueued == []


def test_a_project_too_large_for_the_model_is_refused_and_nothing_is_queued():
    snapshots = FakeSnapshots(error=InputTooLargeError("too large"))
    service, repo, queue = make_service(
        roles={("p1", 1): "editor"}, snapshots=snapshots
    )

    with pytest.raises(InputTooLargeError):
        asyncio.run(service.create_job(prioritize(), 1))

    assert repo.jobs == {} and queue.enqueued == []


def test_a_job_that_needs_no_project_data_takes_no_snapshot():
    snapshots = FakeSnapshots()
    service, _, _ = make_service(snapshots=snapshots)

    job = asyncio.run(service.create_job(JobCreate(type="hello"), 1))

    assert snapshots.calls == [] and job.input is None


def test_every_job_type_has_a_required_role_and_project_jobs_are_known_types():
    assert set(JOB_ROLES) == set(get_args(JobType))
    assert PROJECT_JOBS <= set(get_args(JobType))


# --- limits on AI jobs ---

EDITOR = {("p1", 1): "editor"}


def seed(repo, user_id=1, status="succeeded", job_type="prioritize", age=None):
    """A job that already exists, `age` old."""
    created = datetime.now(UTC) - (age or timedelta())
    job_id = f"seed-{len(repo.jobs)}"
    repo.jobs[job_id] = {
        "_id": job_id,
        "type": job_type,
        "status": status,
        "user_id": user_id,
        "created_at": created,
    }


def refused(service, repo, queue, snapshots, message):
    with pytest.raises(RateLimitedError, match=message):
        asyncio.run(service.create_job(prioritize(), 1))
    assert queue.enqueued == [] and snapshots.calls == []


def limited_service(limits=None, **kwargs):
    snapshots = FakeSnapshots()
    service, repo, queue = make_service(
        roles=EDITOR, snapshots=snapshots, limits=limits, **kwargs
    )
    return service, repo, queue, snapshots


def test_only_one_analysis_runs_at_a_time_per_user():
    service, repo, queue, snapshots = limited_service()
    seed(repo, status="running")

    refused(service, repo, queue, snapshots, "already running")


def test_a_queued_analysis_also_blocks_a_new_one():
    service, repo, queue, snapshots = limited_service()
    seed(repo, status="queued")

    refused(service, repo, queue, snapshots, "already running")


def test_a_finished_analysis_does_not_block_a_new_one():
    service, repo, queue, _ = limited_service()
    seed(repo, status="succeeded")
    seed(repo, status="failed")

    job = asyncio.run(service.create_job(prioritize(), 1))

    assert queue.enqueued == [(job.id, "prioritize")]


def test_somebody_elses_running_analysis_does_not_block_me():
    service, repo, queue, _ = limited_service()
    seed(repo, user_id=2, status="running")

    asyncio.run(service.create_job(prioritize(), 1))

    assert len(queue.enqueued) == 1


def test_the_daily_limit_per_user_is_enforced_and_says_so():
    service, repo, queue, snapshots = limited_service(AiJobLimits(per_user_per_day=2))
    seed(repo)
    seed(repo)

    refused(service, repo, queue, snapshots, "all 2 AI analyses for today")


def test_below_the_daily_limit_a_job_is_accepted():
    service, repo, queue, _ = limited_service(AiJobLimits(per_user_per_day=2))
    seed(repo)

    asyncio.run(service.create_job(prioritize(), 1))

    assert len(queue.enqueued) == 1


def test_yesterdays_jobs_do_not_count_toward_todays_limit():
    service, repo, queue, _ = limited_service(AiJobLimits(per_user_per_day=1))
    seed(repo, age=timedelta(days=1, minutes=1))

    asyncio.run(service.create_job(prioritize(), 1))

    assert len(queue.enqueued) == 1


def test_the_total_daily_limit_protects_the_provider():
    service, repo, queue, snapshots = limited_service(AiJobLimits(per_day=3))
    for other_user in (2, 3, 4):
        seed(repo, user_id=other_user)

    refused(service, repo, queue, snapshots, "reached its daily limit")


def test_other_job_types_are_neither_limited_nor_counted():
    service, repo, queue, _ = limited_service(
        AiJobLimits(per_user_per_day=1, per_day=1)
    )
    for _ in range(3):
        seed(repo, job_type="hello", status="running")

    asyncio.run(service.create_job(prioritize(), 1))
    hello = asyncio.run(service.create_job(JobCreate(type="hello"), 1))

    assert hello.type == "hello"


def test_someone_without_access_learns_nothing_from_the_limits():
    service, repo, queue, snapshots = limited_service()
    seed(repo, user_id=2, status="running")
    service.access_repo.roles[("p1", 2)] = "viewer"

    with pytest.raises(PermissionDeniedError):
        asyncio.run(service.create_job(prioritize(), 2))


def test_the_limits_apply_to_every_ai_job_type():
    assert AI_JOBS <= set(get_args(JobType))
    assert AI_JOBS == {"prioritize", "document_to_project"}


def test_other_peoples_jobs_do_not_use_up_my_personal_daily_limit():
    service, repo, queue, _ = limited_service(
        AiJobLimits(per_user_per_day=1, per_day=100)
    )
    seed(repo, user_id=2)
    seed(repo, user_id=3)

    asyncio.run(service.create_job(prioritize(), 1))

    assert len(queue.enqueued) == 1


def upload(service, filename="Spec.MD", content=b"# Plan", user_id=1):
    return asyncio.run(service.create_document_job(filename, content, user_id))


def test_an_uploaded_document_is_stored_and_queued():
    service, repo, queue = make_service()

    job = upload(service)

    assert job.file_key == f"documents/1/{job.id}.md"
    assert service.files.objects == {job.file_key: (b"# Plan", "text/markdown")}
    assert job.input == {"max_tokens": 3500}
    assert (job.type, job.status, job.project_id) == (
        "document_to_project",
        "queued",
        None,
    )
    assert queue.enqueued == [(job.id, "document_to_project")]


@pytest.mark.parametrize(
    ("filename", "content", "error"),
    [
        pytest.param("a.pdf", b"text", BusinessLogicError, id="wrong_extension"),
        pytest.param("a.txt", b"%PDF-1.7", BusinessLogicError, id="pdf_magic_bytes"),
        pytest.param(
            "a.txt",
            b"a" * (MAX_DOCUMENT_BYTES + 1),
            InputTooLargeError,
            id="too_large",
        ),
    ],
)
def test_a_refused_file_is_neither_stored_nor_counted(filename, content, error):
    service, repo, queue = make_service()

    with pytest.raises(error):
        upload(service, filename, content)

    assert service.files.objects == {} and repo.jobs == {} and queue.enqueued == []


def test_a_file_of_exactly_the_maximum_size_is_accepted():
    service, _, _ = make_service()
    assert upload(service, "a.txt", b"a" * MAX_DOCUMENT_BYTES).status == "queued"


def test_uploads_are_limited_like_other_ai_jobs():
    service, repo, _ = make_service(limits=AiJobLimits(per_user_per_day=1))
    first = upload(service)
    repo.jobs[first.id]["status"] = "succeeded"

    with pytest.raises(RateLimitedError):
        upload(service)

    assert len(service.files.objects) == 1


def test_nothing_is_recorded_when_storage_is_down():
    service, repo, queue = make_service()
    service.files.error = StorageUnavailableError("down")

    with pytest.raises(StorageUnavailableError):
        upload(service)

    assert repo.jobs == {} and queue.enqueued == []


def test_a_document_job_cannot_be_started_without_a_file():
    service, repo, _ = make_service()

    with pytest.raises(BusinessLogicError, match="POST /documents"):
        asyncio.run(service.create_job(JobCreate(type="document_to_project"), 1))

    assert repo.jobs == {}
