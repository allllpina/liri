"""A purpose-built view of a project for the AI worker.

The worker never reads the project database. It gets this snapshot, taken by
the API when the job is created. It is a whitelist: only the fields below are
copied, so a field added to the database later is not sent to a model by default.
Hourly rates, costs, user ids and custom fields other than the deadline never
get in.
"""

import json
from collections.abc import Iterable
from typing import Any

from pydantic import BaseModel

from app.db.models import (
    BoardDocument,
    Deadline,
    PageDocument,
    Priority,
    ProjectDocument,
    Status,
    TaskDocument,
)

NAME_LIMIT = 200
TEXT_LIMIT = 300


def _clip(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _in_order[T](items: Iterable[T], ids: list[str], id_of) -> list[T]:
    """`items` in the order of `ids`; the ones `ids` does not list come last."""
    position = {item_id: index for index, item_id in enumerate(ids)}
    return sorted(items, key=lambda item: position.get(id_of(item), len(position)))


def _without_empty(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in values.items()
        if value not in (None, "", [], False)
    }


class SnapshotTask(BaseModel):
    ref: str  # short alias ("t1") that stands for the task in the prompt
    id: str  # the real id: kept for validating the answer, never sent to a model
    name: str
    description: str = ""
    status: Status
    priority: Priority | None = None  # set by a person; the model must not change it
    tags: list[str] = []
    deadline: str | None = None
    deadline_expired: bool = False
    assignee_roles: list[str] = []  # job titles of the assignees: no names, no ids

    def for_prompt(self) -> dict[str, Any]:
        return _without_empty(
            {
                "ref": self.ref,
                "name": self.name,
                "description": self.description,
                "status": self.status,
                "priority": self.priority,
                "tags": self.tags,
                "deadline": self.deadline,
                "deadline_expired": self.deadline_expired,
                "assignee_roles": self.assignee_roles,
            }
        )


class SnapshotBoard(BaseModel):
    name: str
    description: str = ""
    tasks: list[SnapshotTask] = []


class SnapshotPage(BaseModel):
    name: str
    description: str = ""
    boards: list[SnapshotBoard] = []


class ProjectSnapshot(BaseModel):
    name: str
    description: str = ""
    pages: list[SnapshotPage] = []

    @classmethod
    def from_documents(
        cls,
        project: ProjectDocument,
        pages: list[PageDocument],
        boards: list[BoardDocument],
        tasks: list[TaskDocument],
        *,
        text_limit: int = TEXT_LIMIT,
    ) -> "ProjectSnapshot":
        """Pure: takes what the repositories read, does no I/O.

        Pages, boards and tasks come out in the order the project lists them
        (page_ids, board_ids, task_ids), whatever order they were read in.
        Boards and tasks whose parent is missing are dropped.
        """
        boards_of: dict[str, list[BoardDocument]] = {}
        for board in boards:
            boards_of.setdefault(board.page_id, []).append(board)
        tasks_of: dict[str, list[TaskDocument]] = {}
        for task in tasks:
            tasks_of.setdefault(task.board_id, []).append(task)

        counter = 0
        snapshot_pages = []
        for page in _in_order(pages, project.page_ids, lambda p: p.id):
            snapshot_boards = []
            for board in _in_order(
                boards_of.get(page.id, []), page.board_ids, lambda b: b.id
            ):
                snapshot_tasks = []
                for task in _in_order(
                    tasks_of.get(board.id, []), board.task_ids, lambda t: t.id
                ):
                    counter += 1
                    snapshot_tasks.append(
                        _snapshot_task(f"t{counter}", task, text_limit)
                    )
                snapshot_boards.append(
                    SnapshotBoard(
                        name=_clip(board.name, NAME_LIMIT),
                        description=_clip(board.description, text_limit),
                        tasks=snapshot_tasks,
                    )
                )
            snapshot_pages.append(
                SnapshotPage(
                    name=_clip(page.name, NAME_LIMIT),
                    description=_clip(page.description, text_limit),
                    boards=snapshot_boards,
                )
            )
        return cls(
            name=_clip(project.name, NAME_LIMIT),
            description=_clip(project.description, text_limit),
            pages=snapshot_pages,
        )

    def tasks(self) -> list[SnapshotTask]:
        return [
            task for page in self.pages for board in page.boards for task in board.tasks
        ]

    def tasks_to_prioritize(self) -> list[SnapshotTask]:
        """The tasks that still need a priority: not set by a person, not finished."""
        return [
            task
            for task in self.tasks()
            if task.priority is None and task.status != "complete"
        ]

    def task_ids_by_ref(self) -> dict[str, str]:
        """Maps the aliases a model answers with back to real task ids."""
        return {task.ref: task.id for task in self.tasks()}

    def to_prompt_json(self) -> str:
        """The compact JSON a model reads. Empty values are left out to save tokens:
        no "priority" means no priority is set. Real ids are not included."""
        document = _without_empty(
            {
                "project": self.name,
                "description": self.description,
                "pages": [
                    _without_empty(
                        {
                            "page": page.name,
                            "description": page.description,
                            "boards": [
                                _without_empty(
                                    {
                                        "board": board.name,
                                        "description": board.description,
                                        "tasks": [t.for_prompt() for t in board.tasks],
                                    }
                                )
                                for board in page.boards
                            ],
                        }
                    )
                    for page in self.pages
                ],
            }
        )
        return json.dumps(document, ensure_ascii=False, separators=(",", ":"))


def _snapshot_task(ref: str, task: TaskDocument, text_limit: int) -> SnapshotTask:
    deadline = next((f for f in task.custom_fields if isinstance(f, Deadline)), None)
    roles = list(dict.fromkeys(c.role for c in task.collaborators))
    return SnapshotTask(
        ref=ref,
        id=task.id,
        name=_clip(task.name, NAME_LIMIT),
        description=_clip(task.description, text_limit),
        status=task.status,
        priority=task.priority,
        tags=[_clip(tag, NAME_LIMIT) for tag in task.tags],
        deadline=deadline.date if deadline else None,
        deadline_expired=deadline.is_expired if deadline else False,
        assignee_roles=[_clip(role, NAME_LIMIT) for role in roles],
    )
