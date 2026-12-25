"""The Celery application: the entry point of the ai_worker container.

    celery -A app.jobs.celery_app worker

The API process only imports this module to put tasks on the queue; the worker
process executes them. The outcome of a job is stored in the `jobs` collection
and announced over Redis pub/sub, so Celery's own result backend is not used.
"""

from celery import Celery

from app.core.config import get_worker_settings
from app.jobs.names import REAP_TASK_NAME

settings = get_worker_settings()
# runner.run_job stops a job at `job_timeout_seconds`. The Celery limits are the
# safety nets behind it: the soft one raises inside the task, the hard one kills
# the process (the reaper then closes the job).
SOFT_TIME_LIMIT = settings.job_timeout_seconds + 30
HARD_TIME_LIMIT = settings.job_timeout_seconds + 60

celery_app = Celery(
    "liri",
    broker=settings.redis_url.get_secret_value(),
    include=["app.jobs.tasks"],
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
    # --- Reliability ---
    # Acknowledge a message after the task ends, not when it starts: if the whole
    # worker dies, a message it had received but not finished is delivered again.
    # run_job's atomic claim makes sure a job still runs at most once.
    task_acks_late=True,
    # One message at a time per process: with long tasks, prefetching would leave
    # jobs waiting behind a busy process while another one sits idle.
    worker_prefetch_multiplier=1,
    # Small VM: two jobs at a time.
    worker_concurrency=2,
    # Replace a process after N tasks, so a slow memory leak cannot grow forever.
    worker_max_tasks_per_child=100,
    task_default_rate_limit=settings.job_rate_limit,
    task_soft_time_limit=SOFT_TIME_LIMIT,
    task_time_limit=HARD_TIME_LIMIT,
    # An unacknowledged message returns to the queue after this long. It must be
    # longer than any task can run, or a job would be handed out twice.
    broker_transport_options={"visibility_timeout": HARD_TIME_LIMIT + 300},
    # --- Maintenance: Celery beat runs inside the worker (the -B flag) ---
    beat_schedule={
        "reap-stuck-jobs": {
            "task": REAP_TASK_NAME,
            "schedule": settings.job_reap_interval_seconds,
        },
    },
    beat_schedule_filename="/tmp/celerybeat-schedule",  # the app user may not write to cwd
)
