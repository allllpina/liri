"""The "hello" job: walks the whole path (queue, worker, database, events)
without calling any AI. Used to prove the pipeline works."""

import asyncio

from app.db.models import JobDocument
from app.jobs.runner import ReportProgress

STEP_DELAY = 0.5  # seconds between progress steps


async def hello(job: JobDocument, report_progress: ReportProgress) -> dict:
    for progress in (25, 50, 75):
        await asyncio.sleep(STEP_DELAY)
        await report_progress(progress)
    return {"message": f"Hello from the worker, job {job.id}"}
