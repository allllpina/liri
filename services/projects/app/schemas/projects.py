from typing import List, Optional

from pydantic import BaseModel

from app.db.models import (
    BoardDocument,
    Collaborator,
    CustomField,
    PageDocument,
    Priority,
    ProjectDocument,
    Status,
    TaskDocument,
)


class TaskCreate(BaseModel):
    name: str
    description: str = ""

    priority: Priority | None = None

    status: Status = "not_done"

    tags: List[str] = []

    collaborators: List[Collaborator] = []

    custom_fields: List[CustomField] = []


class BoardCreate(BaseModel):
    name: str
    description: str = ""


class PageCreate(BaseModel):
    name: str
    description: str = ""


class ProjectCreate(BaseModel):
    name: str
    description: str = ""
    collaborators: List[Collaborator] = []


class FullBoard(BoardDocument):
    tasks: List[TaskDocument] = []


class FullPage(PageDocument):
    boards: List[FullBoard] = []


class FullProject(ProjectDocument):
    pages: List[FullPage] = []


class CollaboratorCostInfo(BaseModel):
    user_id: int
    hourly_rate: float
    hours_worked: float
    total_pay: float


class TaskPriceInfo(BaseModel):
    task_id: str
    name: str
    total_cost: Optional[float]
    cost_breakdown: List[CollaboratorCostInfo]


class BoardPriceInfo(BaseModel):
    board_id: str
    name: str
    overall: float
    per_task: List[TaskPriceInfo]


class PagePriceInfo(BaseModel):
    page_id: str
    name: str
    overall: float
    per_board: List[BoardPriceInfo]


class ProjectPriceReport(BaseModel):
    project_id: str
    project_name: str
    overall: float
    per_page: List[PagePriceInfo]


class TaskUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    priority: Priority | None = None
    status: Status | None = None
    tags: Optional[List[str]] = None
    collaborators: Optional[List[Collaborator]] = None
    custom_fields: Optional[List[CustomField]] = None
    time_to_complete: Optional[float] = None


class BoardUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class PageUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    collaborators: Optional[List[Collaborator]] = None


class TaskMove(BaseModel):
    to_board_id: str
