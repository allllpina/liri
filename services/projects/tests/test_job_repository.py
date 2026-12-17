import asyncio
from datetime import UTC, datetime

from app.db.client import create_mongo_client
from app.repositories import JobRepository
from tests.conftest import MONGO_HOST, MONGO_PORT, TEST_DB_NAME


def _job(job_id: str, status: str = "queued") -> dict:
    now = datetime.now(UTC)
    return {
        "_id": job_id,
        "type": "hello",
        "status": status,
        "user_id": 1,
        "created_at": now,
        "updated_at": now,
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
