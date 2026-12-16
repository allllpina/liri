"""Privacy rules: who may see hourly rates and costs. Pure functions, no I/O."""

from typing import TypeVar

from app.db.models import Collaborator, TaskDocument

T = TypeVar("T")


def hide_rates(
    collaborators: list[Collaborator], keep_for: int | None = None
) -> list[Collaborator]:
    """Copies of the collaborators without a hourly_rate (except for `keep_for`)."""
    return [
        c if c.user_id == keep_for else c.model_copy(update={"hourly_rate": None})
        for c in collaborators
    ]


def without_cost(doc: T) -> T:
    """Costs are derived from rates (cost / hours = rate), so they are as private as the rates."""
    doc.cost = 0.0
    return doc


def without_rates(task: TaskDocument) -> TaskDocument:
    """A task as clients and WebSocket events see it: no rates, no cost."""
    task.collaborators = hide_rates(task.collaborators)
    return without_cost(task)
