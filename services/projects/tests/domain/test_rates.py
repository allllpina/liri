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
def staffed(client, alice, bob, carol):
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
    return {"project": project["id"], "board": board["id"]}


def rates_seen_by(client, headers, project_id) -> dict:
    resp = client.get(f"/projects/{project_id}", headers=headers)
    return {c["user_id"]: c["hourly_rate"] for c in resp.json()["collaborators"]}


def test_owner_sees_every_rate(client, alice, staffed):
    assert rates_seen_by(client, alice, staffed["project"]) == {BOB: 25.0, CAROL: 40.0}


def test_editor_sees_only_their_own_rate(client, bob, staffed):
    assert rates_seen_by(client, bob, staffed["project"]) == {BOB: 25.0, CAROL: None}


def test_viewer_sees_only_their_own_rate(client, carol, staffed):
    assert rates_seen_by(client, carol, staffed["project"]) == {BOB: None, CAROL: 40.0}


def test_my_projects_hides_rates_too(client, bob, staffed):
    mine = client.get("/projects", headers=bob).json()
    assert {c["user_id"]: c["hourly_rate"] for c in mine[0]["collaborators"]} == {
        BOB: 25.0,
        CAROL: None,
    }


def test_task_responses_never_carry_rates(client, alice, staffed):
    task = create_task(
        client,
        alice,
        staffed["board"],
        collaborators=[collaborator(BOB, hourly_rate=999.0)],
    )
    assert task["collaborators"][0]["hourly_rate"] is None

    fetched = client.get(f"/tasks/{task['id']}", headers=alice).json()
    assert fetched["collaborators"][0]["hourly_rate"] is None


def test_the_rate_comes_from_the_project_not_from_the_client(
    client, alice, staffed, mongo_db
):
    task = create_task(
        client,
        alice,
        staffed["board"],
        collaborators=[collaborator(BOB, hourly_rate=999.0)],
    )

    stored = mongo_db["tasks"].find_one({"_id": task["id"]})
    assert stored["collaborators"][0]["hourly_rate"] == 25.0


def test_cost_uses_the_project_rate(client, alice, staffed):
    task = create_task(
        client,
        alice,
        staffed["board"],
        collaborators=[collaborator(BOB, hourly_rate=999.0)],
    )
    client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"status": "complete", "time_to_complete": 2.0},
    )

    report = client.get(
        f"/projects/{staffed['project']}/cost-report", headers=alice
    ).json()

    assert report["overall"] == 50.0  # 25.0 * 2h, not 999.0 * 2h


def test_an_editor_cannot_set_rates_through_a_task(
    client, alice, bob, staffed, mongo_db
):
    task = create_task(client, alice, staffed["board"])

    client.patch(
        f"/tasks/{task['id']}",
        headers=bob,
        json={"collaborators": [collaborator(CAROL, hourly_rate=0.01)]},
    )

    stored = mongo_db["tasks"].find_one({"_id": task["id"]})
    assert stored["collaborators"][0]["hourly_rate"] == 40.0


def test_assigning_a_non_member_is_rejected(client, alice, staffed):
    resp = client.post(
        f"/boards/{staffed['board']}/tasks",
        headers=alice,
        json={"name": "T", "collaborators": [collaborator(99)]},
    )
    assert resp.status_code == 400


def test_websocket_events_do_not_leak_rates(client, alice, bob_token, staffed):
    with project_socket(client, staffed["project"], bob_token) as ws:
        create_task(client, alice, staffed["board"], collaborators=[collaborator(BOB)])
        message = ws.receive_json()

    assert message["category"] == "tasks"
    assert message["content"]["collaborators"][0]["hourly_rate"] is None


def test_reading_a_task_never_damages_its_stored_cost(
    client, alice, bob, staffed, mongo_db
):
    task = create_task(
        client, alice, staffed["board"], collaborators=[collaborator(BOB)]
    )
    client.patch(
        f"/tasks/{task['id']}",
        headers=alice,
        json={"status": "complete", "time_to_complete": 2.0},
    )

    first = client.get(f"/tasks/{task['id']}", headers=alice)
    assert first.json()["cost"] == 50.0  # 25.0 * 2h

    # Readers of any role must leave the stored cost intact.
    for headers in (bob, alice):
        assert client.get(f"/tasks/{task['id']}", headers=headers).status_code == 200
        assert mongo_db["tasks"].find_one({"_id": task["id"]})["cost"] == 50.0
