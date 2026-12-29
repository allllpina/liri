from typing import List, Optional

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.results import DeleteResult, UpdateResult

from app.db.models import PageDocument


class PageRepository:
    """Керує колекцією 'pages' АСИНХРОННО"""

    def __init__(self, db: AsyncDatabase):
        self.collection = db.get_collection("pages")

    async def get_by_id(self, page_id: str) -> Optional[PageDocument]:
        data = await self.collection.find_one({"_id": page_id})
        return PageDocument.model_validate(data) if data else None

    async def create(self, page_data: dict) -> PageDocument:
        await self.collection.insert_one(page_data)
        return PageDocument.model_validate(page_data)

    async def delete(self, page_id: str) -> bool:
        result: DeleteResult = await self.collection.delete_one({"_id": page_id})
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

    async def get_by_project_id(self, project_id: str) -> List[PageDocument]:
        cursor = self.collection.find({"project_id": project_id})
        return [PageDocument.model_validate(doc) async for doc in cursor]

    async def delete_by_project_id(self, project_id: str) -> int:
        result: DeleteResult = await self.collection.delete_many(
            {"project_id": project_id}
        )
        return result.deleted_count

    async def add_board_id(self, page_id: str, board_id: str) -> bool:
        result: UpdateResult = await self.collection.update_one(
            {"_id": page_id}, {"$push": {"board_ids": board_id}}
        )
        return result.matched_count > 0

    async def remove_board_id(self, page_id: str, board_id: str) -> bool:
        result: UpdateResult = await self.collection.update_one(
            {"_id": page_id}, {"$pull": {"board_ids": board_id}}
        )
        return result.matched_count > 0

    async def put(self, data: dict) -> None:
        """Writes the document under its own _id, new or not."""
        await self.collection.replace_one({"_id": data["_id"]}, data, upsert=True)
