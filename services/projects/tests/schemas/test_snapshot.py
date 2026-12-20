import json

from app.db.models import (
    BoardDocument,
    Checkbox,
    Collaborator,
    Deadline,
    Dropdown,
    PageDocument,
    ProjectDocument,
    TaskDocument,
    Text,
)
from app.schemas.snapshot import ProjectSnapshot


def project(page_ids=("pg1",), **extra) -> ProjectDocument:
    return ProjectDocument(
        id="proj-1",
        owner_id=1,
        name=extra.pop("name", "Website"),
        description=extra.pop("description", "Redo the site"),
        collaborators=[],
        page_ids=list(page_ids),
        **extra,
    )


def page(page_id="pg1", board_ids=("b1",), **extra) -> PageDocument:
    return PageDocument(
        id=page_id,
        project_id="proj-1",
        name=extra.pop("name", "Launch"),
        description=extra.pop("description", ""),
        board_ids=list(board_ids),
        **extra,
    )


def board(board_id="b1", page_id="pg1", task_ids=(), **extra) -> BoardDocument:
    return BoardDocument(
        id=board_id,
        project_id="proj-1",
        page_id=page_id,
        name=extra.pop("name", "Todo"),
        description=extra.pop("description", ""),
        task_ids=list(task_ids),
        **extra,
    )


def task(task_id, board_id="b1", **extra) -> TaskDocument:
    values = {
        "id": task_id,
        "project_id": "proj-1",
        "board_id": board_id,
        "name": task_id,
        "description": "",
        "collaborators": [],
        "status": "not_done",
        "tags": [],
        "custom_fields": [],
    }
    values.update(extra)
    return TaskDocument(**values)


def snapshot(tasks, boards=None, pages=None, proj=None, **options) -> ProjectSnapshot:
    return ProjectSnapshot.from_documents(
        proj or project(),
        pages or [page()],
        boards or [board(task_ids=[t.id for t in tasks])],
        tasks,
        **options,
    )


def test_pages_boards_and_tasks_follow_the_order_the_project_lists_them():
    pages = [page("pg2", ["b2"], name="Second"), page("pg1", ["b1"], name="First")]
    boards = [
        board("b2", "pg2", ["t3"], name="B2"),
        board("b1", "pg1", ["t2", "t1"], name="B1"),
    ]
    tasks = [task("t1"), task("t3", "b2"), task("t2")]

    result = ProjectSnapshot.from_documents(
        project(["pg1", "pg2"]), pages, boards, tasks
    )

    assert [p.name for p in result.pages] == ["First", "Second"]
    assert [t.id for t in result.pages[0].boards[0].tasks] == ["t2", "t1"]


def test_tasks_get_short_refs_that_map_back_to_their_ids():
    result = snapshot([task("task-aaa"), task("task-bbb")])

    assert [t.ref for t in result.tasks()] == ["t1", "t2"]
    assert result.task_ids_by_ref() == {"t1": "task-aaa", "t2": "task-bbb"}


def test_the_prompt_uses_refs_and_never_the_real_ids():
    result = snapshot([task("secret-task-id-1", name="Fix login")])

    prompt = result.to_prompt_json()

    assert '"ref":"t1"' in prompt
    assert "secret-task-id-1" not in prompt
    assert "proj-1" not in prompt


def test_rates_costs_and_user_ids_never_get_into_the_snapshot():
    secret_task = task(
        "t1",
        collaborators=[
            Collaborator(user_id=424242, role="developer", hourly_rate=987.65)
        ],
        cost=31337.5,
    )
    result = snapshot([secret_task])

    everything = result.model_dump_json() + result.to_prompt_json()

    for secret in ("987.65", "424242", "31337", "hourly_rate", "user_id", "cost"):
        assert secret not in everything


def test_only_the_job_titles_of_assignees_are_kept_once_each():
    people = [
        Collaborator(user_id=1, role="developer"),
        Collaborator(user_id=2, role="designer"),
        Collaborator(user_id=3, role="developer"),
    ]

    result = snapshot([task("t1", collaborators=people)])

    assert result.tasks()[0].assignee_roles == ["developer", "designer"]


def test_a_priority_set_by_a_person_is_kept_and_an_empty_one_is_left_out():
    result = snapshot([task("t1", priority="high"), task("t2")])

    prompt = json.loads(result.to_prompt_json())
    tasks = prompt["pages"][0]["boards"][0]["tasks"]
    assert tasks[0]["priority"] == "high"
    assert "priority" not in tasks[1]


def test_only_the_deadline_is_taken_from_the_custom_fields():
    fields = [
        Text(type="text", text="PRIVATE-NOTE"),
        Checkbox(type="checkbox", checked=True, text="PRIVATE-CHECK"),
        Dropdown(type="dropdown", elements=["PRIVATE-A"], index_of_selected=0),
        Deadline(type="deadline_date", date="2026-12-31", is_expired=True),
    ]

    result = snapshot([task("t1", custom_fields=fields)])

    only = result.tasks()[0]
    assert (only.deadline, only.deadline_expired) == ("2026-12-31", True)
    assert "PRIVATE" not in result.model_dump_json()


def test_long_texts_are_cut_and_short_ones_are_not():
    long_text = "word " * 200
    result = snapshot(
        [task("t1", description=long_text), task("t2", description="short")],
        text_limit=50,
    )

    first, second = result.tasks()
    assert len(first.description) <= 50 and first.description.endswith("…")
    assert second.description == "short"


def test_boards_and_tasks_without_a_parent_are_dropped():
    tasks = [task("t1"), task("orphan", board_id="nowhere")]
    boards = [board("b1", task_ids=["t1"]), board("lost", page_id="nowhere")]

    result = ProjectSnapshot.from_documents(project(), [page()], boards, tasks)

    assert [t.id for t in result.tasks()] == ["t1"]
    assert len(result.pages[0].boards) == 1


def test_empty_values_are_left_out_of_the_prompt_to_save_tokens():
    result = snapshot([task("t1", name="Only a name")], proj=project(description=""))

    prompt = result.to_prompt_json()

    for empty in ("description", "tags", "deadline", "assignee_roles", "[]", "null"):
        assert empty not in prompt


def test_non_latin_text_stays_readable_in_the_prompt():
    result = snapshot([task("t1", name="Зробити звіт")])

    assert "Зробити звіт" in result.to_prompt_json()
    assert "\\u" not in result.to_prompt_json()


def test_a_project_without_pages_gives_an_empty_snapshot():
    result = ProjectSnapshot.from_documents(project([]), [], [], [])

    assert result.tasks() == []
    assert json.loads(result.to_prompt_json()) == {
        "project": "Website",
        "description": "Redo the site",
    }


def test_only_unprioritized_unfinished_tasks_need_a_priority():
    result = snapshot(
        [
            task("a"),
            task("b", priority="low"),
            task("c", status="complete"),
            task("d", status="in_progress"),
        ]
    )

    assert [t.id for t in result.tasks_to_prioritize()] == ["a", "d"]
