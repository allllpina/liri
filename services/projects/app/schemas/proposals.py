"""What an AI job proposes.

A proposal changes nothing by itself: the user reviews it, and the Projects
Service applies what was accepted. It carries real task ids (not the short refs
the model saw), so applying it needs no snapshot.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.db.models import Priority


class PriorityProposal(BaseModel):
    task_id: str
    task_name: str
    priority: Priority
    reason: str


class PrioritizationProposal(BaseModel):
    kind: Literal["prioritization"] = "prioritization"
    items: list[PriorityProposal]
    # Tasks that needed a priority but got no valid one from the model.
    skipped_task_ids: list[str]


class Requirement(BaseModel):
    id: str  # r1, r2, ...: how the plan will refer to it
    text: str
    quote: str  # copied from the document by code, not written by the model


# The limits matter because an edited plan comes back from the browser.
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Description = Annotated[str, StringConstraints(max_length=300)]
Tag = Annotated[str, StringConstraints(max_length=30)]


class PlannedTask(BaseModel):
    name: Name
    description: Description
    tags: list[Tag] = Field(max_length=10)
    requirement_ids: list[str] = Field(max_length=10)


class PlannedBoard(BaseModel):
    name: Name
    tasks: list[PlannedTask] = Field(max_length=150)


class PlannedPage(BaseModel):
    name: Name
    boards: list[PlannedBoard] = Field(max_length=50)


class ProjectPlan(BaseModel):
    """A new project, proposed from a document."""

    name: Name
    description: Description
    pages: list[PlannedPage] = Field(max_length=30)


class ApplyPlan(BaseModel):
    """What the user accepted (and perhaps edited)."""

    plan: ProjectPlan


class AppliedProject(BaseModel):
    project_id: str
