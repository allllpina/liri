"""Turns an accepted proposal into a real project. The user does this, never the
model: see the "AI only proposes" rule.

Every id is derived from the job, so applying the same proposal again (a double
click, a retry after a failure) rewrites the same documents instead of making a
second project. Mongo runs without transactions here, so the project itself is
written last: until then nobody can see the parts.
"""

from uuid import NAMESPACE_URL, uuid5

from app.repositories import (
    BoardRepository,
    JobRepository,
    PageRepository,
    ProjectRepository,
    TaskRepository,
)
from app.schemas.projects import TaskCreate
from app.schemas.proposals import PlannedTask, ProjectPlan

from .exceptions import BusinessLogicError, NotFoundError, PermissionDeniedError


class ApplyService:
    def __init__(
        self,
        job_repo: JobRepository,
        project_repo: ProjectRepository,
        page_repo: PageRepository,
        board_repo: BoardRepository,
        task_repo: TaskRepository,
    ):
        self.job_repo = job_repo
        self.project_repo = project_repo
        self.page_repo = page_repo
        self.board_repo = board_repo
        self.task_repo = task_repo

    async def create_project_from_job(
        self, job_id: str, plan: ProjectPlan, user_id: int
    ) -> str:
        """The id of the project made from this job's proposal."""
        job = await self.job_repo.get_by_id(job_id)
        if not job:
            raise NotFoundError(f"Job {job_id} not found")
        if job.user_id != user_id:
            raise PermissionDeniedError("This job belongs to another user")
        if job.type != "document_to_project" or job.status != "succeeded":
            raise BusinessLogicError("This job has no project proposal")

        def new_id(path: str) -> str:
            return str(uuid5(NAMESPACE_URL, f"liri:job:{job_id}:{path}"))

        project_id = new_id("project")
        if await self.project_repo.get_by_id(project_id):
            return project_id

        texts = {r["id"]: r["text"] for r in job.result["requirements"]}
        page_ids = []
        for p, page in enumerate(plan.pages):
            page_id = new_id(f"{p}")
            page_ids.append(page_id)
            board_ids = []
            for b, board in enumerate(page.boards):
                board_id = new_id(f"{p}.{b}")
                board_ids.append(board_id)
                task_ids = []
                for t, task in enumerate(board.tasks):
                    task_id = new_id(f"{p}.{b}.{t}")
                    task_ids.append(task_id)
                    await self.task_repo.put(
                        _task(task, texts)
                        | {
                            "_id": task_id,
                            "project_id": project_id,
                            "board_id": board_id,
                        }
                    )
                await self.board_repo.put(
                    {
                        "_id": board_id,
                        "project_id": project_id,
                        "page_id": page_id,
                        "name": board.name,
                        "description": "",
                        "task_ids": task_ids,
                    }
                )
            await self.page_repo.put(
                {
                    "_id": page_id,
                    "project_id": project_id,
                    "name": page.name,
                    "description": "",
                    "board_ids": board_ids,
                }
            )
        await self.project_repo.put(
            {
                "_id": project_id,
                "owner_id": user_id,
                "name": plan.name,
                "description": plan.description,
                "collaborators": [],
                "page_ids": page_ids,
            }
        )
        return project_id


def _task(task: PlannedTask, texts: dict[str, str]) -> dict:
    """A new task, with the requirements it covers written into its description."""
    covered = [f"- {texts[i]}" for i in task.requirement_ids if i in texts]
    description = task.description
    if covered:
        description += "\n\nRequirements:\n" + "\n".join(covered)
    return TaskCreate(
        name=task.name, description=description.strip(), tags=task.tags
    ).model_dump()
