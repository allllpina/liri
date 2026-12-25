"""Project -> page -> board -> task: creation, editing, moving and cascade deletes."""

from tests.helpers import (
    ALICE,
    collaborator,
    create_board,
    create_page,
    create_project,
    create_task,
)
from tests.invariants import assert_consistent


def build_tree(client, headers):
    project = create_project(client, headers)
    page = create_page(client, headers, project["id"])
    board = create_board(client, headers, page["id"])
    task = create_task(client, headers, board["id"])
    return project, page, board, task


def test_creating_the_full_hierarchy_links_every_level(client, alice, mongo_db):
    project, page, board, task = build_tree(client, alice)

    assert task["board_id"] == board["id"]
    assert task["project_id"] == project["id"]
    # Defaults of TaskCreate
    assert task["priority"] is None
    assert task["status"] == "not_done"

    resp = client.get(f"/projects/{project['id']}", headers=alice)
    assert resp.json()["page_ids"] == [page["id"]]

    resp = client.get(f"/pages/{page['id']}", headers=alice)
    assert resp.json()["board_ids"] == [board["id"]]

    resp = client.get(f"/boards/{board['id']}", headers=alice)
    assert resp.json()["task_ids"] == [task["id"]]

    assert_consistent(mongo_db)


def test_edit_page_board_and_task(client, alice):
    _, page, board, task = build_tree(client, alice)

    resp = client.patch(
        f"/pages/{page['id']}",
        headers=alice,
        json={"name": "New page name"},
    )
    assert resp.status_code == 200 and resp.json()["name"] == "New page name"

    resp = client.patch(
        f"/boards/{board['id']}",
        headers=alice,
        json={"name": "New board name"},
    )
    assert resp.status_code == 200 and resp.json()["name"] == "New board name"

    resp = client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"priority": "high", "tags": ["backend"]},
    )
    assert resp.status_code == 200
    assert resp.json()["priority"] == "high"
    assert resp.json()["tags"] == ["backend"]


def test_move_task_between_boards(client, alice, mongo_db):
    _, page, board_a, task = build_tree(client, alice)
    board_b = create_board(client, alice, page["id"], name="Done")

    resp = client.post(
        f"/tasks/{task['id']}/move",
        headers=alice,
        json={"to_board_id": board_b["id"]},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "success"}

    giver = client.get(f"/boards/{board_a['id']}", headers=alice).json()
    receiver = client.get(f"/boards/{board_b['id']}", headers=alice).json()
    assert giver["task_ids"] == []
    assert receiver["task_ids"] == [task["id"]]

    moved = client.get(f"/tasks/{task['id']}", headers=alice).json()
    assert moved["board_id"] == board_b["id"]

    assert_consistent(mongo_db)


def test_move_task_to_a_board_of_another_project_is_rejected(client, alice):
    _, _, _, task = build_tree(client, alice)
    other_project = create_project(client, alice, name="Other")
    other_page = create_page(client, alice, other_project["id"])
    foreign_board = create_board(client, alice, other_page["id"])

    resp = client.post(
        f"/tasks/{task['id']}/move",
        headers=alice,
        json={"to_board_id": foreign_board["id"]},
    )
    assert resp.status_code == 400


def test_delete_task_unlinks_it_from_the_board(client, alice, mongo_db):
    _, _, board, task = build_tree(client, alice)

    resp = client.delete(f"/tasks/{task['id']}", headers=alice)
    assert resp.status_code == 200

    assert client.get(f"/tasks/{task['id']}", headers=alice).status_code == 404
    board_now = client.get(f"/boards/{board['id']}", headers=alice).json()
    assert board_now["task_ids"] == []

    assert_consistent(mongo_db)


def test_delete_page_cascades_to_boards_and_tasks(client, alice, mongo_db):
    _, page, board, task = build_tree(client, alice)

    resp = client.delete(f"/pages/{page['id']}", headers=alice)
    assert resp.status_code == 200
    assert resp.json()["deleted_boards"] == 1
    assert resp.json()["deleted_tasks"] == 1

    assert client.get(f"/boards/{board['id']}", headers=alice).status_code == 404
    assert client.get(f"/tasks/{task['id']}", headers=alice).status_code == 404

    assert_consistent(mongo_db)


def test_delete_project_cascades_to_everything_below(client, alice, mongo_db):
    project, page, board, task = build_tree(client, alice)

    resp = client.delete(f"/projects/{project['id']}", headers=alice)
    assert resp.status_code == 200
    body = resp.json()
    assert (body["deleted_pages"], body["deleted_boards"], body["deleted_tasks"]) == (
        1,
        1,
        1,
    )

    assert client.get(f"/pages/{page['id']}", headers=alice).status_code == 404
    assert client.get(f"/tasks/{task['id']}", headers=alice).status_code == 404

    assert_consistent(mongo_db)


def test_cost_report_sums_completed_tasks(client, alice):
    project = create_project(
        client, alice, collaborators=[collaborator(ALICE, hourly_rate=10.0)]
    )
    page = create_page(client, alice, project["id"])
    board = create_board(client, alice, page["id"])
    task = create_task(client, alice, board["id"], collaborators=[collaborator(ALICE)])

    resp = client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"status": "complete", "time_to_complete": 2.0},
    )
    assert resp.status_code == 200, resp.text

    resp = client.get(f"/projects/{project['id']}/cost-report", headers=alice)
    assert resp.status_code == 200, resp.text
    assert resp.json()["overall"] == 20.0  # 10.0 per hour * 2.0 hours


def test_cascade_delete_also_removes_boards_missing_from_the_page_array(
    client, alice, mongo_db
):
    project, page, _, _ = build_tree(client, alice)
    # Simulate a half-finished write: the board exists, but was never linked into the page.
    mongo_db["boards"].insert_one(
        {"_id": "orphan-board", "page_id": page["id"], "project_id": project["id"]}
    )
    mongo_db["tasks"].insert_one(
        {"_id": "orphan-task", "board_id": "orphan-board", "project_id": project["id"]}
    )

    resp = client.delete(f"/projects/{project['id']}", headers=alice)

    assert resp.status_code == 200
    assert mongo_db["boards"].count_documents({}) == 0
    assert mongo_db["tasks"].count_documents({}) == 0
