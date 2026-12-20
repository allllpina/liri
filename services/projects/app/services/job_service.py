from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.exceptions import QueueUnavailableError
from app.db.models import JobDocument
from app.repositories import AccessRepository, JobRepository
from app.schemas.jobs import JobCreate

from .exceptions import NotFoundError, PermissionDeniedError
from .permissions import ensure_role


class JobQueue(Protocol):
    """What the service needs from the queue. The Celery adapter lives in app.jobs."""

    async def enqueue(self, job_id: str, job_type: str) -> None: ...


class JobService:
    def __init__(
        self,
        job_repo: JobRepository,
        access_repo: AccessRepository,
        queue: JobQueue,
    ):
        self.job_repo = job_repo
        self.access_repo = access_repo
        self.queue = queue

    async def create_job(
        self, data: JobCreate, user_id: int, *, job_input: dict | None = None
    ) -> JobDocument:
        """Stores a queued job and hands it to the queue; the work happens in the worker."""
        if data.project_id:
            await ensure_role(self.access_repo, user_id, data.project_id, "editor")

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

    async def get_job(self, job_id: str, user_id: int) -> JobDocument:
        job = await self.job_repo.get_by_id(job_id)
        if not job:
            raise NotFoundError(f"Job {job_id} not found")
        if job.user_id != user_id:
            raise PermissionDeniedError("This job belongs to another user")
        return job
