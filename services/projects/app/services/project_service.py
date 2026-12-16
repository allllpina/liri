import uuid
from typing import List

from app.db.models import ProjectDocument, Role
from app.domain.privacy import hide_rates, without_rates
from app.domain.roles import resolve_role
from app.repositories import (
    AccessRepository,
    BoardRepository,
    PageRepository,
    ProjectRepository,
    TaskRepository,
)
from app.schemas.projects import (
    FullBoard,
    FullPage,
    FullProject,
    ProjectCreate,
    ProjectPriceReport,
    ProjectUpdate,
)

from .exceptions import BusinessLogicError, NotFoundError, PermissionDeniedError
from .page_service import PageService
from .permissions import ensure_role


class ProjectService:
    def __init__(
        self,
        project_repo: ProjectRepository,
        page_repo: PageRepository,  # Потрібні для LLM dump
        board_repo: BoardRepository,  # Потрібні для LLM dump
        task_repo: TaskRepository,  # Потрібні для LLM dump
        access_repo: AccessRepository,
        page_service: PageService,
    ):
        self.project_repo = project_repo
        self.page_repo = page_repo
        self.board_repo = board_repo
        self.task_repo = task_repo
        self.access_repo = access_repo
        self.page_service = page_service

    async def _ensure_access(
        self, user_id: int, project_id: str, minimum: Role = "viewer"
    ) -> Role:
        return await ensure_role(self.access_repo, user_id, project_id, minimum)

    async def _present(self, project: ProjectDocument, user_id: int) -> ProjectDocument:
        """What this user may see: owners get the live cost, others only their own rate."""
        if project.my_role == "owner":
            project.cost = await self.task_repo.sum_cost({"project_id": project.id})
        else:
            project.collaborators = hide_rates(project.collaborators, keep_for=user_id)
            project.cost = 0.0
        return project

    async def create_project(
        self, project_data: ProjectCreate, user_id: int
    ) -> ProjectDocument:
        """(C) Creates a project; the authenticated user becomes its owner."""
        doc_data = project_data.model_dump()
        doc_data["_id"] = str(uuid.uuid4())
        doc_data["owner_id"] = user_id  # never trust the client for this
        doc_data["page_ids"] = []
        project = await self.project_repo.create(doc_data)
        project.my_role = "owner"
        return project

    async def get_project(
        self, project_id: str, user_id: int, minimum: Role = "viewer"
    ) -> ProjectDocument:
        """(R) Get a project (404 if it does not exist, 403 if the user is not allowed)."""
        project = await self.project_repo.get_by_id(project_id)
        if not project:
            raise NotFoundError(f"Project {project_id} not found")

        project.my_role = await self._ensure_access(user_id, project_id, minimum)
        return await self._present(project, user_id)

    async def get_user_projects(self, user_id: int) -> List[ProjectDocument]:
        """(R) All projects the user is a member of, with their role in each."""
        projects = await self.project_repo.get_projects_by_user(user_id)
        for project in projects:
            project.my_role = resolve_role(
                project.owner_id,
                [c.model_dump() for c in project.collaborators],
                user_id,
            )
            await self._present(project, user_id)
        return projects

    async def update_project(
        self, project_id: str, update_data: ProjectUpdate, user_id: int
    ) -> ProjectDocument:
        """(U) Name/description: editors. Members, permissions and rates: owner only."""
        project = await self.get_project(project_id, user_id, "editor")

        update_dict = update_data.model_dump(exclude_unset=True)
        if not update_dict:
            raise BusinessLogicError("No fields to update")
        if "collaborators" in update_dict and project.my_role != "owner":
            raise PermissionDeniedError(
                "Only the owner can change members, permissions and rates"
            )

        if not await self.project_repo.update(project_id, update_dict):
            raise NotFoundError(f"Project {project_id} not found or no changes made")

        updated = await self.project_repo.get_by_id(project_id)
        updated.my_role = project.my_role
        return await self._present(updated, user_id)

    async def delete_project(self, project_id: str, user_id: int) -> dict:
        """(D) Cascade-deletes a project -> pages -> boards -> tasks.

        Cascade by project_id (every child carries it), bottom-up. The project
        document and its access record go last, so a failed delete can simply
        be retried by the user: every step is idempotent.
        """
        await self.get_project(project_id, user_id, "owner")

        deleted_tasks = await self.task_repo.delete_by_project_id(project_id)
        deleted_boards = await self.board_repo.delete_by_project_id(project_id)
        deleted_pages = await self.page_repo.delete_by_project_id(project_id)

        await self.project_repo.delete(project_id)

        return {
            "deleted_project": project_id,
            "deleted_pages": deleted_pages,
            "deleted_boards": deleted_boards,
            "deleted_tasks": deleted_tasks,
        }

    async def get_full_project_for_llm(
        self, project_id: str, user_id: int
    ) -> FullProject:
        """
        Збирає (гідратує) повний JSON проекту для LLM.
        """

        project = await self.get_project(project_id, user_id, "owner")
        if not project:
            raise NotFoundError(f"Project {project_id} not found")

        project.collaborators = hide_rates(project.collaborators)

        full_pages = []
        pages = await self.page_repo.get_by_project_id(project.id)

        for page in pages:
            full_boards = []
            boards = await self.board_repo.get_by_page_id(page.id)
            for board in boards:
                tasks = await self.task_repo.get_by_board_id(board.id)
                tasks = [without_rates(t) for t in tasks]

                full_boards.append(FullBoard(**board.model_dump(), tasks=tasks))
            full_pages.append(FullPage(**page.model_dump(), boards=full_boards))

        return FullProject(**project.model_dump(), pages=full_pages)

    async def get_project_price_report(
        self, project_id: str, user_id: int
    ) -> ProjectPriceReport:
        """
        Розраховує фінансовий звіт для проекту,
        делегуючи роботу сервісу сторінок.
        """
        project = await self.get_project(project_id, user_id, "owner")
        if not project:
            raise NotFoundError(f"Project {project_id} not found")

        project_total_cost = 0.0
        pages_reports = []

        for page_id in project.page_ids:
            try:
                page_report = await self.page_service.get_page_price_report(
                    page_id, user_id
                )
                pages_reports.append(page_report)
                project_total_cost += page_report.overall

            except NotFoundError:
                pass

        return ProjectPriceReport(
            project_id=project.id,
            project_name=project.name,
            overall=project_total_cost,
            per_page=pages_reports,
        )
