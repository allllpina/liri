from typing import Optional

from pymongo.asynchronous.collection import AsyncCollection
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.results import DeleteResult, UpdateResult

from app.db.models import TaskDocument


class TaskRepository:
    """Керує колекцією 'tasks' АСИНХРОННО"""

    def __init__(self, db: AsyncDatabase):
        self.collection: AsyncCollection = db.get_collection("tasks")

    async def get_by_id(self, task_id: str) -> Optional[TaskDocument]:
        data = await self.collection.find_one({"_id": task_id})
        return TaskDocument.model_validate(data) if data else None

    async def create(self, task_data: dict) -> TaskDocument:
        await self.collection.insert_one(task_data)
        return TaskDocument.model_validate(task_data)

    async def delete(self, task_id: str) -> bool:
        result: DeleteResult = await self.collection.delete_one({"_id": task_id})
        return result.deleted_count > 0

    async def update(self, doc_id: str, update_data: dict) -> bool:
        """
        Загальний метод оновлення.
        'update_data' - це словник з полями для $set.
        """
        result: UpdateResult = await self.collection.update_one(
            {"_id": doc_id}, {"$set": update_data}
        )
        return result.matched_count > 0

    async def get_by_project_id(self, project_id: str) -> list[TaskDocument]:
        cursor = self.collection.find({"project_id": project_id})
        return [TaskDocument.model_validate(doc) async for doc in cursor]

    async def get_by_board_id(self, board_id: str) -> list[TaskDocument]:
        cursor = self.collection.find({"board_id": board_id})
        return [TaskDocument.model_validate(doc) async for doc in cursor]

    async def delete_by_board_id(self, board_id: str) -> int:
        result: DeleteResult = await self.collection.delete_many({"board_id": board_id})
        return result.deleted_count

    async def delete_by_project_id(self, project_id: str) -> int:
        result: DeleteResult = await self.collection.delete_many(
            {"project_id": project_id}
        )
        return result.deleted_count

    async def update_board_id(self, task_id: str, new_board_id: str) -> bool:
        result: UpdateResult = await self.collection.update_one(
            {"_id": task_id}, {"$set": {"board_id": new_board_id}}
        )
        return result.matched_count > 0

    async def sum_cost(self, match: dict) -> float:
        """Total stored cost of the tasks matching `match`."""
        cursor = self.collection.aggregate(
            [{"$match": match}, {"$group": {"_id": None, "total": {"$sum": "$cost"}}}]
        )
        async for doc in cursor:
            return doc["total"]
        return 0.0

    async def put(self, data: dict) -> None:
        """Writes the document under its own _id, new or not."""
        await self.collection.replace_one({"_id": data["_id"]}, data, upsert=True)
