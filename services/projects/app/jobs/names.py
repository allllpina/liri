"""Celery task names, shared by the API (which sends them by name, without
importing the task code) and by the worker (which registers them)."""

TASK_NAMES: dict[str, str] = {
    "hello": "jobs.hello",
    "prioritize": "jobs.prioritize",
    "document_to_project": "jobs.document_to_project",
}

# A maintenance task, not a job type: nobody enqueues it, Celery beat does.
REAP_TASK_NAME = "jobs.reap_stuck"
