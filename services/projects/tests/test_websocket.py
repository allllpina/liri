from app.api.routers import projects as projects_router
from tests.helpers import (
    FakeSocket,
    create_page,
    create_project,
    expect_rejected,
    project_socket,
)

POLICY_VIOLATION = 1008


def test_ws_rejects_a_first_message_without_a_token(client, alice):
    project = create_project(client, alice)
    expect_rejected(client, project["id"], {"type": "auth"})


def test_ws_rejects_an_invalid_token(client, alice):
    project = create_project(client, alice)
    expect_rejected(client, project["id"], {"type": "auth", "token": "not-a-jwt"})


def test_ws_rejects_a_user_without_access(client, alice, bob_token):
    project = create_project(client, alice)
    expect_rejected(client, project["id"], {"type": "auth", "token": bob_token})


def test_ws_rejects_an_unknown_project(client, alice_token):
    expect_rejected(client, "no-such-project", {"type": "auth", "token": alice_token})


def test_ws_rejects_a_connection_that_never_authenticates(client, alice, monkeypatch):
    monkeypatch.setattr(projects_router, "AUTH_TIMEOUT", 0.2)
    project = create_project(client, alice)
    expect_rejected(client, project["id"])  # silence


def test_ws_receives_a_broadcast_when_a_page_is_created(client, alice, alice_token):
    project = create_project(client, alice)

    with project_socket(client, project["id"], alice_token) as ws:
        page = create_page(client, alice, project["id"], name="Live page")
        message = ws.receive_json()

    assert message["category"] == "pages"
    assert message["operation"] == "create"
    assert message["content"]["id"] == page["id"]
    assert message["content"]["name"] == "Live page"


def test_a_dead_connection_does_not_fail_the_request(client, alice):
    project = create_project(client, alice)
    rooms = client.app.state.SOCKETS.active_connections
    rooms[project["id"]] = [FakeSocket(fail=True)]

    resp = client.post(
        f"/projects/{project['id']}/pages", headers=alice, json={"name": "P"}
    )

    assert resp.status_code == 201  # before the fix: 500, although the page was saved
    assert project["id"] not in rooms  # the dead connection was dropped
