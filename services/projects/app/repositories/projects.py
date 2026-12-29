from typing import List, Optional

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.results import DeleteResult, UpdateResult

from app.db.models import ProjectDocument


class ProjectRepository:
    """Керує колекцією 'projects' АСИНХРОННО"""

    def __init__(self, db: AsyncDatabase):
        self.collection = db.get_collection("projects")

    async def get_by_id(self, project_id: str) -> Optional[ProjectDocument]:
        data = await self.collection.find_one({"_id": project_id})
        return ProjectDocument.model_validate(data) if data else None

    async def create(self, project_data: dict) -> ProjectDocument:
        await self.collection.insert_one(project_data)
        return ProjectDocument.model_validate(project_data)

    async def delete(self, project_id: str) -> bool:
        result: DeleteResult = await self.collection.delete_one({"_id": project_id})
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

    async def get_all(self) -> List[ProjectDocument]:
        cursor = self.collection.find({})
        return [ProjectDocument.model_validate(doc) async for doc in cursor]

    async def add_page_id(self, project_id: str, page_id: str) -> bool:
        result: UpdateResult = await self.collection.update_one(
            {"_id": project_id}, {"$push": {"page_ids": page_id}}
        )
        return result.matched_count > 0

    async def remove_page_id(self, project_id: str, page_id: str) -> bool:
        result: UpdateResult = await self.collection.update_one(
            {"_id": project_id}, {"$pull": {"page_ids": page_id}}
        )
        return result.matched_count > 0

    async def get_projects_by_user(self, user_id: int) -> List[ProjectDocument]:
        """
        Знаходить усі проекти, де користувач є адміном АБО колаборатором.
        """
        query = {"$or": [{"owner_id": user_id}, {"collaborators.user_id": user_id}]}
        cursor = self.collection.find(query)
        return [ProjectDocument.model_validate(doc) async for doc in cursor]

    async def put(self, data: dict) -> None:
        """Writes the document under its own _id, new or not."""
        await self.collection.replace_one({"_id": data["_id"]}, data, upsert=True)
