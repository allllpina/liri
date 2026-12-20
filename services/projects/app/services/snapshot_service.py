"""Takes a project's snapshot for an AI job."""

import asyncio

from app.core.tokens import estimate_tokens
from app.repositories import (
    BoardRepository,
    PageRepository,
    ProjectRepository,
    TaskRepository,
)
from app.schemas.snapshot import ProjectSnapshot

from .exceptions import InputTooLargeError, NotFoundError


class SnapshotService:
    """Does not check access: the caller (JobService) decides who may run what."""

    def __init__(
        self,
        project_repo: ProjectRepository,
        page_repo: PageRepository,
        board_repo: BoardRepository,
        task_repo: TaskRepository,
        max_tokens: int,
    ):
        self.project_repo = project_repo
        self.page_repo = page_repo
        self.board_repo = board_repo
        self.task_repo = task_repo
        self.max_tokens = max_tokens

    async def build(self, project_id: str) -> ProjectSnapshot:
        project = await self.project_repo.get_by_id(project_id)
        if not project:
            raise NotFoundError(f"Project {project_id} not found")

        # Three queries for the whole project, not one per page and per board.
        pages, boards, tasks = await asyncio.gather(
            self.page_repo.get_by_project_id(project_id),
            self.board_repo.get_by_project_id(project_id),
            self.task_repo.get_by_project_id(project_id),
        )
        snapshot = ProjectSnapshot.from_documents(project, pages, boards, tasks)

        estimate = estimate_tokens(snapshot.to_prompt_json())
        if estimate > self.max_tokens:
            raise InputTooLargeError(
                f"The project is too large for AI analysis "
                f"(about {estimate} tokens, the limit is {self.max_tokens})"
            )
        return snapshot
