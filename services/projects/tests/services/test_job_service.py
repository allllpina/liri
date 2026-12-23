import asyncio
from datetime import UTC, datetime, timedelta
from typing import get_args

import pytest

from app.core.exceptions import QueueUnavailableError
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
    assert AI_JOBS == {"prioritize"}


def test_other_peoples_jobs_do_not_use_up_my_personal_daily_limit():
    service, repo, queue, _ = limited_service(
        AiJobLimits(per_user_per_day=1, per_day=100)
    )
    seed(repo, user_id=2)
    seed(repo, user_id=3)

    asyncio.run(service.create_job(prioritize(), 1))

    assert len(queue.enqueued) == 1
