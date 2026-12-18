"""Celery tasks. Each one is a thin wrapper that runs an async job to the end."""

import asyncio
from functools import partial

from redis.asyncio import Redis

from app.core.config import get_worker_settings
from app.db.client import create_mongo_client
from app.jobs.celery_app import celery_app
from app.jobs.hello import hello
from app.jobs.names import TASK_NAMES
from app.jobs.runner import Work, run_job
from app.realtime.pubsub import publish_event
from app.repositories import JobRepository


async def _execute(job_id: str, work: Work) -> None:
    # Celery tasks are synchronous, our repositories are async. Each task runs in
    # its own event loop (asyncio.run), and Mongo and Redis clients are bound to
    # the loop they were created in, so they are created here, per task, and
    # closed at the end. A task takes seconds to minutes, so the cost of
    # connecting is negligible.
    settings = get_worker_settings()
    db_name = settings.database_name.get_secret_value()
    mongo = create_mongo_client(
        settings.database_host,
        settings.database_port,
        db_name,
        user=settings.database_user,
        password=settings.database_password,
    )
    redis = Redis.from_url(settings.redis_url.get_secret_value())
    try:
        repo = JobRepository(mongo.get_database(db_name))
        await run_job(
            job_id,
            repo,
            partial(publish_event, redis),
            work,
            timeout=settings.job_timeout_seconds,
        )
    finally:
        await redis.aclose()
        mongo.close()


@celery_app.task(name=TASK_NAMES["hello"])
def hello_task(job_id: str) -> None:
    asyncio.run(_execute(job_id, hello))
