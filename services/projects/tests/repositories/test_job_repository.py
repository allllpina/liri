import asyncio
from datetime import UTC, datetime, timedelta

from app.db.client import create_mongo_client
from app.repositories import JobRepository
from tests.conftest import MONGO_HOST, MONGO_PORT, TEST_DB_NAME


def _job(job_id: str, status: str = "queued", age: timedelta = timedelta()) -> dict:
    changed = datetime.now(UTC) - age
    return {
        "_id": job_id,
        "type": "hello",
        "status": status,
        "user_id": 1,
        "created_at": changed,
        "updated_at": changed,
    }


def with_repo(scenario):
    """Runs `scenario(repo)` with a client created inside the event loop, the way
    the worker does it."""

    async def main():
        client = create_mongo_client(MONGO_HOST, MONGO_PORT, TEST_DB_NAME)
        try:
            return await scenario(JobRepository(client.get_database(TEST_DB_NAME)))
        finally:
            client.close()

    return asyncio.run(main())


def test_only_one_claim_wins():
    async def scenario(repo):
        await repo.create(_job("claim-1"))
        first = await repo.claim("claim-1")
        second = await repo.claim("claim-1")
        return first, second, (await repo.get_by_id("claim-1")).status

    assert with_repo(scenario) == (True, False, "running")


def test_a_job_that_is_not_queued_cannot_be_claimed():
    async def scenario(repo):
        await repo.create(_job("claim-2", status="succeeded"))
        return await repo.claim("claim-2"), await repo.claim("missing")

    assert with_repo(scenario) == (False, False)


def test_update_refreshes_updated_at_and_reports_unknown_jobs():
    async def scenario(repo):
        created = await repo.create(_job("update-1"))
        assert await repo.update("update-1", {"progress": 50}) is True
        updated = await repo.get_by_id("update-1")
        return (
            updated.progress,
            updated.updated_at > created.updated_at,
            await repo.update("missing", {"progress": 1}),
        )

    assert with_repo(scenario) == (50, True, False)


def test_fail_stale_closes_only_overdue_jobs_in_the_given_status():
    hour = timedelta(hours=1)

    async def scenario(repo):
        await repo.create(_job("old-running", "running", age=hour))
        await repo.create(_job("fresh-running", "running"))
        await repo.create(_job("old-queued", "queued", age=hour))
        await repo.create(_job("old-done", "succeeded", age=hour))

        cutoff = datetime.now(UTC) - timedelta(minutes=10)
        failed = await repo.fail_stale("running", before=cutoff, error="gone")
        statuses = {
            job_id: (await repo.get_by_id(job_id)).status
            for job_id in ("old-running", "fresh-running", "old-queued", "old-done")
        }
        again = await repo.fail_stale("running", before=cutoff, error="gone")
        done = await repo.get_by_id("old-running")
        return [j.id for j in failed], statuses, again, done.error, done.finished_at

    ids, statuses, again, error, finished_at = with_repo(scenario)

    assert ids == ["old-running"]
    assert statuses == {
        "old-running": "failed",
        "fresh-running": "running",  # still alive
        "old-queued": "queued",  # another status: not touched by this call
        "old-done": "succeeded",  # finished jobs are never touched
    }
    assert again == []  # nothing left to close
    assert error == "gone"
    assert finished_at is not None


# --- counting jobs, for the limits on AI jobs ---


def _typed(job_id: str, job_type: str, user_id: int = 1, **extra) -> dict:
    return {**_job(job_id, **extra), "type": job_type, "user_id": user_id}


def test_jobs_are_counted_by_type_user_and_start_of_day():
    async def scenario(repo):
        today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        await repo.create(_typed("a", "prioritize"))
        await repo.create(_typed("b", "prioritize", user_id=2))
        await repo.create(_typed("c", "hello"))
        await repo.create(_typed("d", "prioritize", age=timedelta(days=2)))
        types = ["prioritize"]
        return (
            await repo.count_since(types=types, since=today),
            await repo.count_since(types=types, since=today, user_id=1),
            await repo.count_since(types=["hello"], since=today),
        )

    assert with_repo(scenario) == (2, 1, 1)


def test_a_user_has_an_active_job_while_it_is_queued_or_running():
    async def scenario(repo):
        await repo.create(_typed("q", "prioritize", status="queued"))
        await repo.create(_typed("r", "prioritize", user_id=2, status="running"))
        await repo.create(_typed("s", "prioritize", user_id=3, status="succeeded"))
        await repo.create(_typed("f", "prioritize", user_id=4, status="failed"))
        await repo.create(_typed("h", "hello", user_id=5, status="running"))
        types = ["prioritize"]
        return [
            await repo.has_active(types=types, user_id=user) for user in (1, 2, 3, 4, 5)
        ]

    assert with_repo(scenario) == [True, True, False, False, False]
