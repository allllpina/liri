"""The life of a job: queued -> running -> succeeded | failed.

Knows nothing about Celery, so it can be tested with plain fakes.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol

from app.core.exceptions import JobError
from app.db.models import JobDocument, JobTokens
from app.repositories import JobRepository

logger = logging.getLogger(__name__)

Publish = Callable[[dict], Awaitable[None]]


class ReportProgress(Protocol):
    """What the work gets to report with: call it with the progress (0-100),
    and say how many tokens a model call cost."""

    async def __call__(self, progress: int) -> None: ...

    async def add_tokens(self, input_tokens: int, output_tokens: int) -> None: ...


# The actual work: gets the job and a progress callback, returns the job's result.
Work = Callable[[JobDocument, ReportProgress], Awaitable[dict]]


class _Reporter:
    def __init__(self, save: Callable[..., Awaitable[None]]):
        self._save = save
        self.tokens = JobTokens()

    async def __call__(self, progress: int) -> None:
        await self._save(progress=progress)

    async def add_tokens(self, input_tokens: int, output_tokens: int) -> None:
        # Written together with the final state, not on every call.
        self.tokens = JobTokens(
            input=self.tokens.input + input_tokens,
            output=self.tokens.output + output_tokens,
        )

    def spent(self) -> dict:
        """The tokens to store with the final state (nothing if none were spent)."""
        if not (self.tokens.input or self.tokens.output):
            return {}
        return {"tokens": self.tokens.model_dump()}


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

    report_progress = _Reporter(save)

    try:
        async with asyncio.timeout(timeout):
            result = await work(job, report_progress)
    except TimeoutError:
        logger.error("Job %s timed out after %ss", job_id, timeout)
        await save(
            status="failed",
            error="The job took too long and was stopped.",
            finished_at=datetime.now(UTC),
            **report_progress.spent(),
        )
        return
    except JobError as exc:
        # The work chose the text for the user; the cause goes to the log.
        logger.warning("Job %s failed: %s", job_id, exc, exc_info=True)
        await save(
            status="failed",
            error=str(exc),
            finished_at=datetime.now(UTC),
            **report_progress.spent(),
        )
        return
    except Exception:
        # (the existing comment and logger.exception stay)
        logger.exception("Job %s failed", job_id)
        await save(
            status="failed",
            error="The job failed. Please try again.",
            finished_at=datetime.now(UTC),
            **report_progress.spent(),
        )
        return

    await save(
        status="succeeded",
        progress=100,
        result=result,
        finished_at=datetime.now(UTC),
        **report_progress.spent(),
    )
