import asyncio

from celery import Celery
from kombu.exceptions import KombuError

from app.core.exceptions import QueueUnavailableError
from app.jobs.celery_app import celery_app
from app.jobs.names import TASK_NAMES


class CeleryJobQueue:
    """Puts a job on the Celery queue. Implements services.job_service.JobQueue."""

    def __init__(self, app: Celery = celery_app):
        self._app = app

    async def enqueue(self, job_id: str, job_type: str) -> None:
        try:
            # send_task blocks while it talks to Redis: keep it off the event loop.
            await asyncio.to_thread(
                self._app.send_task, TASK_NAMES[job_type], args=[job_id]
            )
        except (KombuError, OSError) as err:
            raise QueueUnavailableError(
                "The job queue is unavailable, try again later"
            ) from err
