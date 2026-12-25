from datetime import UTC, datetime
from typing import Literal, Optional

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.db.models import JobDocument


class JobRepository:
    def __init__(self, db: AsyncDatabase):
        self.collection = db.get_collection("jobs")

    async def create(self, job_data: dict) -> JobDocument:
        await self.collection.insert_one(job_data)
        return JobDocument.model_validate(job_data)

    async def get_by_id(self, job_id: str) -> Optional[JobDocument]:
        data = await self.collection.find_one({"_id": job_id})
        return JobDocument.model_validate(data) if data else None

    async def claim(self, job_id: str) -> bool:
        """queued -> running, atomically. False if someone else already took the job.

        A task can be delivered twice (e.g. after a worker crash); only one
        delivery may run the job.
        """
        result = await self.collection.update_one(
            {"_id": job_id, "status": "queued"},
            {"$set": {"status": "running", "updated_at": datetime.now(UTC)}},
        )
        return result.modified_count > 0

    async def update(self, job_id: str, update_data: dict) -> bool:
        update_data = {**update_data, "updated_at": datetime.now(UTC)}
        result = await self.collection.update_one(
            {"_id": job_id}, {"$set": update_data}
        )
        return result.matched_count > 0

    async def fail_stale(
        self,
        status: Literal["queued", "running"],
        *,
        before: datetime,
        error: str,
    ) -> list[JobDocument]:
        """Fails every job that sits in `status` and has not changed since `before`.

        Each job is closed atomically with the same condition, so one that moved on
        in the meantime is left alone. Returns the jobs that were failed.
        """
        stale = {"status": status, "updated_at": {"$lt": before}}
        ids = [doc["_id"] async for doc in self.collection.find(stale, {"_id": 1})]

        failed = []
        for job_id in ids:
            now = datetime.now(UTC)
            doc = await self.collection.find_one_and_update(
                {"_id": job_id, **stale},
                {
                    "$set": {
                        "status": "failed",
                        "error": error,
                        "updated_at": now,
                        "finished_at": now,
                    }
                },
                return_document=ReturnDocument.AFTER,
            )
            if doc:
                failed.append(JobDocument.model_validate(doc))
        return failed

    async def count_since(
        self, *, types: list[str], since: datetime, user_id: int | None = None
    ) -> int:
        """Jobs of these types created at or after `since` (of one user, or of all)."""
        query: dict = {"type": {"$in": types}, "created_at": {"$gte": since}}
        if user_id is not None:
            query["user_id"] = user_id
        return await self.collection.count_documents(query)

    async def has_active(self, *, types: list[str], user_id: int) -> bool:
        """Whether the user has a job of these types that is queued or running."""
        query = {
            "user_id": user_id,
            "type": {"$in": types},
            "status": {"$in": ["queued", "running"]},
        }
        return await self.collection.count_documents(query, limit=1) > 0
