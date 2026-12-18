"""The life of a job: queued -> running -> succeeded | failed.

Knows nothing about Celery, so it can be tested with plain fakes.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from app.db.models import JobDocument
from app.repositories import JobRepository

logger = logging.getLogger(__name__)

Publish = Callable[[dict], Awaitable[None]]
ReportProgress = Callable[[int], Awaitable[None]]
# The actual work: gets the job and a progress callback, returns the job's result.
Work = Callable[[JobDocument, ReportProgress], Awaitable[dict]]


def job_updated_event(job: JobDocument) -> dict:
    """A small event: for the result, clients read GET /jobs/{id}."""
    return {
        "type": "job_updated",
        "job_id": job.id,
        "user_id": job.user_id,
        "project_id": job.project_id,
        "status": job.status,
        "progress": job.progress,
        "error": job.error,
    }


async def run_job(
    job_id: str,
    repo: JobRepository,
    publish: Publish,
    work: Work,
    *,
    timeout: float,
) -> None:
    if not await repo.claim(job_id):
        logger.info("Job %s is not queued (missing or taken): skipping", job_id)
        return
    job = await repo.get_by_id(job_id)
    if job is None:  # deleted between claim and read
        return
    await publish(job_updated_event(job))

    async def save(**changes) -> None:
        nonlocal job
        await repo.update(job_id, changes)
        job = job.model_copy(update=changes)
        await publish(job_updated_event(job))

    async def report_progress(progress: int) -> None:
        await save(progress=progress)

    try:
        async with asyncio.timeout(timeout):
            result = await work(job, report_progress)
    except TimeoutError:
        logger.error("Job %s timed out after %ss", job_id, timeout)
        await save(
            status="failed",
            error="The job took too long and was stopped.",
            finished_at=datetime.now(UTC),
        )
        return
    except Exception:
        # An isolation boundary: whatever the work raises, the job must end up
        # "failed" instead of staying "running" forever. The details go to the
        # log, not to the client.
        logger.exception("Job %s failed", job_id)
        await save(
            status="failed",
            error="The job failed. Please try again.",
            finished_at=datetime.now(UTC),
        )
        return

    await save(
        status="succeeded",
        progress=100,
        result=result,
        finished_at=datetime.now(UTC),
    )
