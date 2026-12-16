"""Who may do what in a project, derived from the project document itself.

There is no separate access list: `owner_id` is the owner and every other
member is an entry in `collaborators`. One source of truth, nothing to keep in sync.
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.models import Role
from app.domain.roles import resolve_role


class AccessRepository:
    def __init__(self, db: AsyncDatabase):
        self.collection = db.get_collection("projects")

    async def get_role(self, project_id: str, user_id: int) -> Role | None:
        """The user's role, or None if they are not a member (or no such project)."""
        project = await self.collection.find_one(
            {"_id": project_id}, {"owner_id": 1, "collaborators": 1}
        )
        if project is None:
            return None
        return resolve_role(
            project["owner_id"], project.get("collaborators", []), user_id
        )

    async def get_rates(self, project_id: str) -> dict[int, float]:
        """Hourly rate of every member. The owner counts as 0 unless listed as a collaborator."""
        project = await self.collection.find_one(
            {"_id": project_id}, {"owner_id": 1, "collaborators": 1}
        )
        if project is None:
            return {}
        rates = {project["owner_id"]: 0.0}
        for collaborator in project.get("collaborators", []):
            rates[collaborator["user_id"]] = collaborator.get("hourly_rate") or 0.0
        return rates
