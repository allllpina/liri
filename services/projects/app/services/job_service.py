import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from app.core.documents import (
    CONTENT_TYPES,
    MAX_DOCUMENT_BYTES,
    DocumentError,
    check_document,
    document_extension,
)
from app.core.exceptions import QueueUnavailableError
from app.db.models import JobDocument, JobType, Role
from app.repositories import AccessRepository, JobRepository
from app.schemas.jobs import JobCreate
from app.schemas.snapshot import ProjectSnapshot

from .exceptions import (
    BusinessLogicError,
    InputTooLargeError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
)
from .permissions import ensure_role

# The lowest role that may start each type of job. A new type must be listed here
# (a test checks it): a project's owner decides what an editor can set off.
JOB_ROLES: dict[JobType, Role] = {
    "hello": "editor",
    "prioritize": "editor",
    "document_to_project": "editor",
}

# Types that work on a project, so they cannot be started without one.
PROJECT_JOBS: set[JobType] = {"prioritize"}
# Types that need an uploaded file: they are started by POST /documents only.
FILE_JOBS: set[JobType] = {"document_to_project"}

# Types that call a language model: these are the ones limited below.
# (document_to_project: from the step that adds its graph).
AI_JOBS: set[JobType] = {"prioritize", "document_to_project"}


@dataclass(frozen=True)
class AiJobLimits:
    """How many AI jobs may be started per day (counted from 00:00 UTC)."""

    per_user_per_day: int = 10
    per_day: int = 50


class SnapshotSource(Protocol):
    """What the service needs to take a project's snapshot (see SnapshotService)."""

    async def build(self, project_id: str) -> ProjectSnapshot: ...


class JobQueue(Protocol):
    """What the service needs from the queue. The Celery adapter lives in app.jobs."""

    async def enqueue(self, job_id: str, job_type: str) -> None: ...


class FileStore(Protocol):
    """What the service needs from object storage (see storage.s3.ObjectStorage).
    Blocking, like the S3 client behind it."""

    def put(self, key: str, data: bytes, content_type: str) -> None: ...


class JobService:
    def __init__(
        self,
        job_repo: JobRepository,
        access_repo: AccessRepository,
        queue: JobQueue,
        snapshots: SnapshotSource,
        files: FileStore,
        limits: AiJobLimits = AiJobLimits(),
        document_max_tokens: int = 3500,
    ):
        self.job_repo = job_repo
        self.access_repo = access_repo
        self.queue = queue
        self.snapshots = snapshots
        self.limits = limits
        self.files = files
        self.document_max_tokens = document_max_tokens

    async def create_job(self, data: JobCreate, user_id: int) -> JobDocument:
        """Stores a queued job and hands it to the queue; the work happens in the worker.

        Everything the worker needs is prepared here, because the worker has no
        access to the project database: for "prioritize", a snapshot of the project.
        """
        if data.type in FILE_JOBS:
            raise BusinessLogicError(
                f"A '{data.type}' job starts with a file: use POST /documents"
            )
        if data.type in PROJECT_JOBS and not data.project_id:
            raise BusinessLogicError(f"A '{data.type}' job needs a project_id")
        if data.project_id:
            await ensure_role(
                self.access_repo, user_id, data.project_id, JOB_ROLES[data.type]
            )
        if data.type in AI_JOBS:
            await self._ensure_within_ai_limits(user_id)
        job_input = await self._input_for(data)

        return await self._queue(
            {
                "_id": uuid4().hex,
                "type": data.type,
                "project_id": data.project_id,
                "user_id": user_id,
                "input": job_input,
            }
        )

    async def create_document_job(
        self, filename: str, content: bytes, user_id: int
    ) -> JobDocument:
        """Stores an uploaded document and queues the job that will read it."""
        job_type: JobType = "document_to_project"
        if len(content) > MAX_DOCUMENT_BYTES:
            raise InputTooLargeError(
                f"The file is larger than {MAX_DOCUMENT_BYTES // (1024 * 1024)} MB."
            )
        try:
            extension = document_extension(filename)
            # Refuse a broken file before it takes storage and a daily analysis.
            check_document(content, extension)
        except DocumentError as err:
            raise BusinessLogicError(str(err)) from err
        await self._ensure_within_ai_limits(user_id)

        job_id = uuid4().hex
        # The user's file name never becomes part of the key.
        key = f"documents/{user_id}/{job_id}{extension}"
        await asyncio.to_thread(self.files.put, key, content, CONTENT_TYPES[extension])
        return await self._queue(
            {
                "_id": job_id,
                "type": job_type,
                "project_id": None,
                "user_id": user_id,
                "file_key": key,
                "input": {"max_tokens": self.document_max_tokens},
            }
        )

    async def _queue(self, fields: dict) -> JobDocument:
        now = datetime.now(UTC)
        job = await self.job_repo.create(
            {
                **fields,
                "status": "queued",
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

    async def _ensure_within_ai_limits(self, user_id: int) -> None:
        """Checked before the project is read: a refusal must be cheap."""
        types = list(AI_JOBS)
        if await self.job_repo.has_active(types=types, user_id=user_id):
            raise RateLimitedError(
                "An analysis is already running for your account. "
                "Wait for it to finish."
            )
        today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        used = await self.job_repo.count_since(
            types=types, since=today, user_id=user_id
        )
        if used >= self.limits.per_user_per_day:
            raise RateLimitedError(
                f"You have used all {self.limits.per_user_per_day} AI analyses "
                "for today. The limit resets at 00:00 UTC."
            )
        if (
            await self.job_repo.count_since(types=types, since=today)
            >= self.limits.per_day
        ):
            raise RateLimitedError(
                "The AI service has reached its daily limit. Please try again tomorrow."
            )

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
