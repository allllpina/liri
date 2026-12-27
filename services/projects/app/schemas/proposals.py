"""What an AI job proposes.

A proposal changes nothing by itself: the user reviews it, and the Projects
Service applies what was accepted. It carries real task ids (not the short refs
the model saw), so applying it needs no snapshot.
"""

from typing import Literal

from pydantic import BaseModel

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
