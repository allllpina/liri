from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.exceptions import QueueUnavailableError
from app.db.models import JobDocument, JobType, Role
from app.repositories import AccessRepository, JobRepository
from app.schemas.jobs import JobCreate
from app.schemas.snapshot import ProjectSnapshot

from .exceptions import BusinessLogicError, NotFoundError, PermissionDeniedError
from .permissions import ensure_role

# The lowest role that may start each type of job. A new type must be listed here
# (a test checks it): a project's owner decides what an editor can set off.
JOB_ROLES: dict[JobType, Role] = {
    "hello": "editor",
    "prioritize": "editor",
}

# Types that work on a project, so they cannot be started without one.
PROJECT_JOBS: set[JobType] = {"prioritize"}


class SnapshotSource(Protocol):
    """What the service needs to take a project's snapshot (see SnapshotService)."""

    async def build(self, project_id: str) -> ProjectSnapshot: ...


class JobQueue(Protocol):
    """What the service needs from the queue. The Celery adapter lives in app.jobs."""

    async def enqueue(self, job_id: str, job_type: str) -> None: ...


class JobService:
    def __init__(
        self,
        job_repo: JobRepository,
        access_repo: AccessRepository,
        queue: JobQueue,
        snapshots: SnapshotSource,
    ):
        self.job_repo = job_repo
        self.access_repo = access_repo
        self.queue = queue
        self.snapshots = snapshots

    async def create_job(self, data: JobCreate, user_id: int) -> JobDocument:
        """Stores a queued job and hands it to the queue; the work happens in the worker.

        Everything the worker needs is prepared here, because the worker has no
        access to the project database: for "prioritize", a snapshot of the project.
        """
        if data.type in PROJECT_JOBS and not data.project_id:
            raise BusinessLogicError(f"A '{data.type}' job needs a project_id")
        if data.project_id:
            await ensure_role(
                self.access_repo, user_id, data.project_id, JOB_ROLES[data.type]
            )
        job_input = await self._input_for(data)

        now = datetime.now(UTC)
        job = await self.job_repo.create(
            {
                "_id": uuid4().hex,
                "type": data.type,
                "status": "queued",
                "project_id": data.project_id,
                "user_id": user_id,
                "input": job_input,
                "progress": 0,
                "tokens": {"input": 0, "output": 0},
                "created_at": now,
                "updated_at": now,
            }
        )
        try:
            await self.queue.enqueue(job.id, job.type)
        except QueueUnavailableError:
            # Keep the job as a record of the failure instead of leaving it "queued" forever.
            await self.job_repo.update(
                job.id,
                {
                    "status": "failed",
                    "error": "The job queue is unavailable",
                    "finished_at": datetime.now(UTC),
                },
            )
            raise
        return job

    async def _input_for(self, data: JobCreate) -> dict | None:
        if data.type != "prioritize":
            return None
        assert data.project_id  # checked by create_job
        snapshot = await self.snapshots.build(data.project_id)
        if not snapshot.tasks_to_prioritize():
            raise BusinessLogicError(
                "There are no tasks to prioritize: every task already has a "
                "priority or is complete"
            )
        return {"snapshot": snapshot.model_dump()}

    async def get_job(self, job_id: str, user_id: int) -> JobDocument:
        job = await self.job_repo.get_by_id(job_id)
        if not job:
            raise NotFoundError(f"Job {job_id} not found")
        if job.user_id != user_id:
            raise PermissionDeniedError("This job belongs to another user")
        return job
