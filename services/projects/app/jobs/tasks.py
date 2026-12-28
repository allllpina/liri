"""Celery tasks. Each one is a thin wrapper that runs async code to the end."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import partial

from redis.asyncio import Redis

from app.ai.factory import create_document_llm, create_llm
from app.db.client import create_mongo_client
from app.jobs.celery_app import celery_app, settings
from app.jobs.documents import document_work
from app.jobs.hello import hello
from app.jobs.names import REAP_TASK_NAME, TASK_NAMES
from app.jobs.prioritize import prioritize_work
from app.jobs.reaper import reap_stuck_jobs
from app.jobs.runner import Publish, Work, run_job
from app.realtime.pubsub import publish_event
from app.repositories import JobRepository
from app.storage.s3 import ObjectStorage

# A running job that has been silent for longer than its time limits plus this
# margin is dead for sure (the hard limit kills the process at timeout + 60 s).
REAP_MARGIN_SECONDS = 120


@asynccontextmanager
async def _resources() -> AsyncGenerator[tuple[JobRepository, Publish]]:
    # Celery tasks are synchronous, our repositories are async. Each task runs in
    # its own event loop (asyncio.run), and Mongo and Redis clients are bound to
    # the loop they were created in, so they are created here, per task, and
    # closed at the end. A task takes seconds to minutes, so the cost of
    # connecting is negligible.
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
        yield JobRepository(mongo.get_database(db_name)), partial(publish_event, redis)
    finally:
        await redis.aclose()
        mongo.close()


async def _execute(job_id: str, work: Work) -> None:
    async with _resources() as (repo, publish):
        await run_job(job_id, repo, publish, work, timeout=settings.job_timeout_seconds)


async def _reap() -> int:
    async with _resources() as (repo, publish):
        return await reap_stuck_jobs(
            repo,
            publish,
            running_timeout=timedelta(
                seconds=settings.job_timeout_seconds + REAP_MARGIN_SECONDS
            ),
            queue_ttl=timedelta(seconds=settings.job_queue_ttl_seconds),
        )


@celery_app.task(name=TASK_NAMES["hello"])
def hello_task(job_id: str) -> None:
    asyncio.run(_execute(job_id, hello))


@celery_app.task(name=TASK_NAMES["prioritize"])
def prioritize_task(job_id: str) -> None:
    # The model is created inside the job, after it is claimed: a missing key
    # then fails this one job with a clear state instead of leaving it queued.
    asyncio.run(_execute(job_id, prioritize_work(lambda: create_llm(settings))))


@celery_app.task(name=TASK_NAMES["document_to_project"])
def document_to_project_task(job_id: str) -> None:
    work = document_work(
        lambda: ObjectStorage.from_settings(settings),
        lambda: create_document_llm(settings),
    )
    asyncio.run(_execute(job_id, work))


@celery_app.task(name=REAP_TASK_NAME)
def reap_stuck_jobs_task() -> int:
    return asyncio.run(_reap())
