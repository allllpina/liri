from typing import Annotated, List, Literal, Optional, Union

from pydantic import AliasChoices, BaseModel, Field

Role = Literal["owner", "editor", "viewer"]
Priority = Literal["low", "medium", "high"]
Status = Literal["not_done", "in_progress", "complete"]


class Collaborator(BaseModel):
    user_id: int
    role: str  # job title, e.g. "developer" (NOT a permission)
    hourly_rate: float | None = None  # None = hidden from this viewer (or not set)
    # What the member may do in the project. The owner is `owner_id`, not an entry here.
    # Documents from before permissions existed have no value: they were editors.
    permission: Literal["editor", "viewer"] = "editor"


class Deadline(BaseModel):
    type: Literal["deadline_date"]
    date: str
    is_expired: bool


class Checkbox(BaseModel):
    type: Literal["checkbox"]
    checked: bool
    text: str


class Text(BaseModel):
    type: Literal["text"]
    text: str


class Dropdown(BaseModel):
    type: Literal["dropdown"]
    elements: List[str]
    index_of_selected: int


CustomField = Annotated[
    Union[Deadline, Checkbox, Text, Dropdown], Field(discriminator="type")
]


class TaskDocument(BaseModel):
    """Модель, що описує документ в колекції 'tasks'"""

    id: str = Field(..., validation_alias=AliasChoices("_id", "id"))
    project_id: str
    board_id: str
    name: str
    description: str
    collaborators: List[Collaborator]

    priority: Priority | None = None
    status: Status
    tags: List[str]

    custom_fields: List[CustomField]
    time_to_complete: Optional[float] = None

    cost: float = 0.0


class BoardDocument(BaseModel):
    """Модель, що описує документ в колекції 'boards'"""

    id: str = Field(..., validation_alias=AliasChoices("_id", "id"))
    project_id: str
    page_id: str
    name: str
    description: str
    cost: float = 0.0
    task_ids: List[str] = []


class PageDocument(BaseModel):
    """Модель, що описує документ в колекції 'pages'"""

    id: str = Field(..., validation_alias=AliasChoices("_id", "id"))
    project_id: str
    name: str
    description: str
    cost: float = 0.0
    board_ids: List[str] = []


class ProjectDocument(BaseModel):
    """Модель, що описує документ в колекції 'projects'"""

    id: str = Field(..., validation_alias=AliasChoices("_id", "id"))
    owner_id: int
    name: str
    description: str
    collaborators: List[Collaborator]
    cost: float = 0.0

    page_ids: List[str] = []

    my_role: Role | None = None  # computed per request, never stored
