"""The Celery application: the entry point of the ai_worker container.

    celery -A app.jobs.celery_app worker

The API process only imports this module to put tasks on the queue; the worker
process executes them. The outcome of a job is stored in the `jobs` collection
and announced over Redis pub/sub, so Celery's own result backend is not used.
"""

from celery import Celery

from app.core.config import get_worker_settings

settings = get_worker_settings()

celery_app = Celery(
    "liri",
    broker=settings.redis_url.get_secret_value(),
    include=[],  # task modules are added here as they appear (e.g. "app.jobs.tasks")
)

celery_app.conf.update(
    task_default_queue="ai",
    task_ignore_result=True,
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Redis may start after the worker: keep trying instead of exiting.
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=2,
    task_publish_retry_policy={
        "max_retries": 2,
        "interval_start": 0,
        "interval_step": 0.2,
        "interval_max": 0.5,
    },
)
