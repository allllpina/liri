"""What a task costs. Pure rules: no database, nothing is stored here."""

from dataclasses import dataclass

from app.db.models import TaskDocument


@dataclass(frozen=True)
class CostLine:
    user_id: int
    hourly_rate: float
    hours: float
    pay: float


def cost_lines(task: TaskDocument) -> list[CostLine]:
    """Per-assignee cost. A task costs money only once it is complete and has a time."""
    if task.status != "complete" or task.time_to_complete is None:
        return []

    lines = []
    for collaborator in task.collaborators:
        if collaborator.hourly_rate is None:
            # A public view (rates stripped) must never reach this calculation:
            # it would store a wrong cost. Fail loudly instead.
            raise ValueError("Cost calculation needs the stored task, with rates")
        pay = collaborator.hourly_rate * task.time_to_complete
        lines.append(
            CostLine(
                collaborator.user_id,
                collaborator.hourly_rate,
                task.time_to_complete,
                pay,
            )
        )
    return lines


def task_cost(task: TaskDocument) -> float:
    return sum(line.pay for line in cost_lines(task))
