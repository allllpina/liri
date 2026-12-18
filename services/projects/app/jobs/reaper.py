"""Closes jobs that a crashed worker left behind, so none stays "running" (or
"queued") forever."""

import logging
from datetime import UTC, datetime, timedelta

from app.jobs.runner import Publish, job_updated_event
from app.repositories import JobRepository

logger = logging.getLogger(__name__)


async def reap_stuck_jobs(
    repo: JobRepository,
    publish: Publish,
    *,
    running_timeout: timedelta,
    queue_ttl: timedelta,
    now: datetime | None = None,
) -> int:
    """Fails jobs that are overdue and tells their owners. Returns how many.

    "running" and silent for longer than `running_timeout`: the worker died
    (running jobs refresh `updated_at` with every progress step).
    "queued" for longer than `queue_ttl`: the task was lost or never picked up.
    """
    now = now or datetime.now(UTC)
    interrupted = await repo.fail_stale(
        "running",
        before=now - running_timeout,
        error="The job was interrupted. Please try again.",
    )
    expired = await repo.fail_stale(
        "queued",
        before=now - queue_ttl,
        error="The job was not picked up in time. Please try again.",
    )
    for job in [*interrupted, *expired]:
        logger.warning("Reaped job %s (%s)", job.id, job.error)
        await publish(job_updated_event(job))
    return len(interrupted) + len(expired)
