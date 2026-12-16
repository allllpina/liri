import pytest

from tests.helpers import (
    BOB,
    CAROL,
    collaborator,
    create_board,
    create_page,
    create_project,
    create_task,
    project_socket,
)


@pytest.fixture
def costed(client, alice, bob, carol, mongo_db):
    project = create_project(
        client,
        alice,
        collaborators=[
            collaborator(BOB, hourly_rate=25.0, permission="editor"),
            collaborator(CAROL, hourly_rate=40.0, permission="viewer"),
        ],
    )
    page = create_page(client, alice, project["id"])
    board = create_board(client, alice, page["id"])
    task = create_task(client, alice, board["id"], collaborators=[collaborator(BOB)])
    client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"status": "complete", "time_to_complete": 2.0},
    )

    return {
        "project": project["id"],
        "page": page["id"],
        "board": board["id"],
        "task": task["id"],
        "headers": {"owner": alice, "editor": bob, "viewer": carol},
    }


def costs_seen_by(client, headers, ids) -> dict:
    return {
        "project": client.get(f"/projects/{ids['project']}", headers=headers).json()[
            "cost"
        ],
        "mine": client.get("/projects", headers=headers).json()[0]["cost"],
        "page": client.get(f"/pages/{ids['page']}", headers=headers).json()["cost"],
        "board": client.get(f"/boards/{ids['board']}", headers=headers).json()["cost"],
        "task": client.get(f"/tasks/{ids['task']}", headers=headers).json()["cost"],
    }


def test_the_owner_sees_every_cost(client, costed):
    seen = costs_seen_by(client, costed["headers"]["owner"], costed)
    assert seen == {
        "project": 50.0,
        "mine": 50.0,
        "page": 50.0,
        "board": 50.0,
        "task": 50.0,
    }


@pytest.mark.parametrize("role", ["editor", "viewer"])
def test_other_roles_never_see_a_cost(client, costed, role):
    seen = costs_seen_by(client, costed["headers"][role], costed)

    assert set(seen.values()) == {0.0}


def test_reading_as_another_role_does_not_damage_stored_costs(client, costed, mongo_db):
    costs_seen_by(client, costed["headers"]["viewer"], costed)

    assert mongo_db["tasks"].find_one({"_id": costed["task"]})["cost"] == 50.0


def test_write_responses_carry_no_cost(client, costed):
    resp = client.patch(
        f"/pages/{costed['page']}",
        headers=costed["headers"]["editor"],
        json={"name": "Renamed"},
    )

    assert resp.status_code == 200
    assert resp.json()["cost"] == 0.0


def test_websocket_events_carry_no_cost(client, costed, bob_token):
    with project_socket(client, costed["project"], bob_token) as ws:
        client.patch(
            f"/tasks/{costed['task']}",
            headers=costed["headers"]["owner"],
            json={"priority": "high"},
        )
        message = ws.receive_json()

    assert message["content"]["cost"] == 0.0


def test_the_cost_is_stored_when_the_task_changes_not_when_it_is_read(
    client, alice, costed, mongo_db
):
    task = create_task(
        client, alice, costed["board"], collaborators=[collaborator(BOB)]
    )

    client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"status": "complete", "time_to_complete": 2.0},
    )
    assert (
        mongo_db["tasks"].find_one({"_id": task["id"]})["cost"] == 50.0
    )  # no GET happened

    client.patch(f"/tasks/{task['id']}", headers=alice, json={"time_to_complete": 3.0})
    assert mongo_db["tasks"].find_one({"_id": task["id"]})["cost"] == 75.0


def test_reading_never_writes(client, alice, costed, mongo_db):
    task = create_task(
        client, alice, costed["board"], collaborators=[collaborator(BOB)]
    )
    mongo_db["tasks"].update_one({"_id": task["id"]}, {"$set": {"cost": 999.0}})

    seen = client.get(f"/tasks/{task['id']}", headers=alice).json()["cost"]

    assert seen == 999.0  # a read returns what is stored...
    assert (
        mongo_db["tasks"].find_one({"_id": task["id"]})["cost"] == 999.0
    )  # ...and changes nothing


def test_saving_unchanged_values_is_not_an_error(client, alice, costed):
    page = create_page(client, alice, costed["project"], name="Same")

    resp = client.patch(f"/pages/{page['id']}", headers=alice, json={"name": "Same"})

    assert resp.status_code == 200
