from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.db.models import JobStatus, JobTokens, JobType


class JobCreate(BaseModel):
    type: JobType
    project_id: str | None = None


class JobAccepted(BaseModel):
    """The answer to POST /jobs: the job exists, the work has not started."""

    job_id: str
    status: JobStatus


class JobResponse(BaseModel):
    """What GET /jobs/{id} returns. No user_id or storage key: those are internal."""

    id: str
    type: JobType
    status: JobStatus
    project_id: str | None
    progress: int
    result: dict[str, Any] | None
    error: str | None
    tokens: JobTokens
    created_at: datetime
    updated_at: datetime
    finished_at: datetime | None
