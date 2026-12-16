import uuid

from app.db.models import PageDocument, Role
from app.domain.privacy import without_cost
from app.repositories import AccessRepository, PageRepository, ProjectRepository
from app.schemas.projects import PageCreate, PagePriceInfo, PageUpdate

from .board_service import BoardService  # Використовуємо BoardService для каскаду
from .exceptions import BusinessLogicError, NotFoundError
from .permissions import ensure_role


class PageService:
    def __init__(
        self,
        page_repo: PageRepository,
        project_repo: ProjectRepository,
        access_repo: AccessRepository,
        board_service: BoardService,
    ):
        self.page_repo = page_repo
        self.project_repo = project_repo
        self.access_repo = access_repo
        self.board_service = board_service  # Сервіс викликає інший сервіс

    async def _ensure_access(
        self, user_id: int, project_id: str, minimum: Role = "viewer"
    ) -> Role:
        return await ensure_role(self.access_repo, user_id, project_id, minimum)

    async def create_page(
        self, page_data: PageCreate, project_id: str, user_id: int
    ) -> PageDocument:
        """(C) Створює нову сторінку і прив'язує до проекту"""
        await self._ensure_access(user_id, project_id, "editor")

        project = await self.project_repo.get_by_id(project_id)
        if not project:
            raise NotFoundError(f"Project {project_id} not found")

        page_dict = page_data.model_dump()
        page_dict["_id"] = str(uuid.uuid4())
        page_dict["project_id"] = project_id
        page_dict["board_ids"] = []

        new_page = await self.page_repo.create(page_dict)
        await self.project_repo.add_page_id(project_id, new_page.id)

        return new_page

    async def get_page(
        self, page_id: str, user_id: int, minimum: Role = "viewer"
    ) -> PageDocument:
        """(R) Отримати сторінку."""
        page = await self.page_repo.get_by_id(page_id)
        if not page:
            raise NotFoundError(f"Page {page_id} not found")

        role = await self._ensure_access(user_id, page.project_id, minimum)
        page.cost = (
            await self.board_service.cost_of_page(page_id) if role == "owner" else 0.0
        )
        return page

    async def delete_page(self, page_id: str, user_id: int) -> dict:
        """(D) Cascade-deletes a page -> boards -> tasks."""
        page = await self.get_page(page_id, user_id, "editor")

        # Unlink first: from now on the UI no longer sees the page.
        await self.project_repo.remove_page_id(page.project_id, page_id)

        report = await self.board_service.delete_boards_of_page(page_id, user_id)
        await self.page_repo.delete(page_id)

        return {
            "deleted_page": page_id,
            "deleted_boards": report["deleted_boards"],
            "deleted_tasks": report["deleted_tasks"],
        }

    async def update_page(
        self, page_id: str, update_data: PageUpdate, user_id: int
    ) -> PageDocument | None:
        """(U) Оновлює сторінку"""
        _ = await self.get_page(page_id, user_id, "editor")

        update_dict = update_data.model_dump(exclude_unset=True)
        if not update_dict:
            raise BusinessLogicError("No fields to update")

        success = await self.page_repo.update(page_id, update_dict)
        if not success:
            raise NotFoundError(f"Page {page_id} not found or no changes made")

        updated = await self.page_repo.get_by_id(page_id)
        return without_cost(updated)

    async def get_page_price_report(self, page_id: str, user_id: int) -> PagePriceInfo:
        """
        Розраховує фінансовий звіт для ОДНІЄЇ сторінки.
        """
        page = await self.get_page(page_id, user_id, "owner")
        if not page:
            raise NotFoundError(f"Page {page_id} not found")

        page_total_cost = 0.0
        boards_reports = []

        for board_id in page.board_ids:
            try:
                # Викликаємо BoardService, щоб отримати готовий звіт
                board_report = await self.board_service.get_board_price_report(
                    board_id, user_id
                )
                boards_reports.append(board_report)
                page_total_cost += board_report.overall
            except NotFoundError:
                # Дошка не знайдена, пропускаємо
                pass

        return PagePriceInfo(
            page_id=page.id,
            name=page.name,
            overall=page_total_cost,
            per_board=boards_reports,
        )
