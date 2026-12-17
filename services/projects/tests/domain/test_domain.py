import pytest

from app.db.models import Collaborator, TaskDocument
from app.domain.costs import task_cost
from app.domain.privacy import hide_rates
from app.domain.roles import at_least, resolve_role


def collab(user_id: int, hourly_rate: float) -> Collaborator:
    return Collaborator(user_id=user_id, role="dev", hourly_rate=hourly_rate)


@pytest.mark.parametrize(
    "role, minimum, expected",
    [
        ("owner", "owner", True),
        ("owner", "viewer", True),
        ("editor", "editor", True),
        ("editor", "owner", False),
        ("viewer", "editor", False),
        (None, "viewer", False),
    ],
)
def test_at_least(role, minimum, expected):
    assert at_least(role, minimum) is expected


def test_resolve_role():
    collaborators = [{"user_id": 2, "permission": "viewer"}, {"user_id": 3}]

    assert resolve_role(1, collaborators, 1) == "owner"
    assert resolve_role(1, collaborators, 2) == "viewer"
    assert resolve_role(1, collaborators, 3) == "editor"  # legacy: no permission
    assert resolve_role(1, collaborators, 4) is None


def test_hide_rates_keeps_only_the_requested_users_rate():
    hidden = hide_rates([collab(1, 10.0), collab(2, 20.0)], keep_for=2)

    assert [c.hourly_rate for c in hidden] == [None, 20.0]


def test_hide_rates_does_not_touch_its_input():
    original = [collab(1, 10.0)]

    hide_rates(original)

    assert original[0].hourly_rate == 10.0


def make_task(status="complete", time=2.0, rates=(25.0, 15.0)) -> TaskDocument:
    return TaskDocument(
        _id="t",
        name="T",
        description="",
        board_id="b",
        project_id="p",
        status=status,
        time_to_complete=time,
        tags=["tag1", "tag2"],
        custom_fields=[],
        collaborators=[
            {"user_id": i, "role": "dev", "hourly_rate": rate}
            for i, rate in enumerate(rates, 1)
        ],
    )


def test_a_complete_task_costs_rate_times_hours_per_assignee():
    assert task_cost(make_task()) == 80.0  # (25 + 15) * 2h


def test_an_unfinished_or_untimed_task_costs_nothing():
    assert task_cost(make_task(status="in_progress")) == 0.0
    assert task_cost(make_task(time=None)) == 0.0


def test_a_task_without_rates_cannot_be_priced():
    stripped = make_task(rates=(None,))
    with pytest.raises(ValueError):
        task_cost(stripped)
