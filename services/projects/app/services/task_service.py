from typing import List, Tuple

from app.db.models import Role, TaskDocument
from app.domain.costs import cost_lines, task_cost
from app.domain.privacy import without_rates
from app.repositories import AccessRepository, TaskRepository
from app.schemas.projects import CollaboratorCostInfo, TaskUpdate
from app.services.assignees import resolve_task_collaborators

from .exceptions import BusinessLogicError, NotFoundError
from .permissions import ensure_role


class TaskService:
    def __init__(self, task_repo: TaskRepository, access_repo: AccessRepository):
        self.task_repo = task_repo
        self.access_repo = access_repo

    async def _ensure_access(
        self, user_id: int, project_id: str, minimum: Role = "viewer"
    ) -> Role:
        return await ensure_role(self.access_repo, user_id, project_id, minimum)

    async def get_task(
        self, task_id: str, user_id: int, minimum: Role = "viewer"
    ) -> TaskDocument:
        """(R) Отримує один таск"""
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundError(f"Task {task_id} not found")

        await self._ensure_access(user_id, task.project_id, minimum)
        return without_rates(task)

    def price_details(
        self, task: TaskDocument
    ) -> Tuple[float, List[CollaboratorCostInfo]]:
        """Cost of a stored task and its per-assignee breakdown. Pure: nothing is stored."""
        lines = cost_lines(task)
        return (
            sum(line.pay for line in lines),
            [
                CollaboratorCostInfo(
                    user_id=line.user_id,
                    hourly_rate=line.hourly_rate,
                    hours_worked=line.hours,
                    total_pay=line.pay,
                )
                for line in lines
            ],
        )

    async def store_cost(self, task_id: str) -> TaskDocument:
        """Keep the stored cost in line with what the task now says (status, time, assignees)."""
        task = await self.task_repo.get_by_id(task_id)
        cost = task_cost(task)
        if task.cost != cost:
            await self.task_repo.update(task_id, {"cost": cost})
            task.cost = cost
        return task

    async def get_task_for_view(self, task_id: str, user_id: int) -> TaskDocument:
        """(R) The task as the API shows it: no rates; the cost for the owner only.

        A plain read: nothing is recalculated or written."""
        task = await self.task_repo.get_by_id(task_id)
        if not task:
            raise NotFoundError(f"Task {task_id} not found")
        role = await self._ensure_access(user_id, task.project_id)

        stored_cost = task.cost
        view = without_rates(task)
        view.cost = stored_cost if role == "owner" else 0.0
        return view

    async def update_task(
        self, task_id: str, update_data: TaskUpdate, user_id: int
    ) -> TaskDocument | None:
        """(U) Оновити таск із перевіркою доступу."""
        task = await self.get_task(task_id, user_id, "editor")

        update_dict = update_data.model_dump(exclude_unset=True)
        if not update_dict:
            raise BusinessLogicError("No fields to update provided")

        if update_data.collaborators is not None:
            resolved = await resolve_task_collaborators(
                self.access_repo, task.project_id, update_data.collaborators
            )
            update_dict["collaborators"] = [c.model_dump() for c in resolved]
        success = await self.task_repo.update(task_id, update_dict)
        if not success:
            raise NotFoundError(f"Task {task_id} could not be updated")

        stored = await self.store_cost(task_id)
        return without_rates(stored)
