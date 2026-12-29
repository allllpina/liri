from typing import List, Optional

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.results import DeleteResult, UpdateResult

from app.db.models import BoardDocument


class BoardRepository:
    """Керує колекцією 'boards' АСИНХРОННО"""

    def __init__(self, db: AsyncDatabase):
        self.collection = db.get_collection("boards")

    async def get_by_id(self, board_id: str) -> Optional[BoardDocument]:
        data = await self.collection.find_one({"_id": board_id})
        return BoardDocument.model_validate(data) if data else None

    async def create(self, board_data: dict) -> BoardDocument:
        await self.collection.insert_one(board_data)
        return BoardDocument.model_validate(board_data)

    async def delete(self, board_id: str) -> bool:
        result: DeleteResult = await self.collection.delete_one({"_id": board_id})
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

    async def get_by_project_id(self, project_id: str) -> List[BoardDocument]:
        cursor = self.collection.find({"project_id": project_id})
        return [BoardDocument.model_validate(doc) async for doc in cursor]

    async def get_by_page_id(self, page_id: str) -> List[BoardDocument]:
        cursor = self.collection.find({"page_id": page_id})
        return [BoardDocument.model_validate(doc) async for doc in cursor]

    async def delete_by_page_id(self, page_id: str) -> int:
        result: DeleteResult = await self.collection.delete_many({"page_id": page_id})
        return result.deleted_count

    async def delete_by_project_id(self, project_id: str) -> int:
        result: DeleteResult = await self.collection.delete_many(
            {"project_id": project_id}
        )
        return result.deleted_count

    async def add_task_id(self, board_id: str, task_id: str):
        result: UpdateResult = await self.collection.update_one(
            {"_id": board_id}, {"$push": {"task_ids": task_id}}
        )
        return result.matched_count > 0

    async def remove_task_id(self, board_id: str, task_id: str):
        result: UpdateResult = await self.collection.update_one(
            {"_id": board_id}, {"$pull": {"task_ids": task_id}}
        )
        return result.matched_count > 0

    async def put(self, data: dict) -> None:
        """Writes the document under its own _id, new or not."""
        await self.collection.replace_one({"_id": data["_id"]}, data, upsert=True)
