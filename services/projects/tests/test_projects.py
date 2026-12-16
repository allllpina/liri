import uuid
from datetime import timedelta

from tests.helpers import ALICE, BOB, collaborator, create_project, make_token


def test_project_crud_lifecycle(client, alice):
    project = create_project(client, alice, name="Roadmap")
    project_id = project["id"]
    assert project["name"] == "Roadmap"
    assert project["page_ids"] == []

    resp = client.get(f"/projects/{project_id}", headers=alice)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Roadmap"

    resp = client.get("/projects", headers=alice)
    assert resp.status_code == 200
    assert project_id in [p["id"] for p in resp.json()]

    resp = client.patch(
        f"/projects/{project_id}",
        headers=alice,
        json={"name": "Renamed"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"

    resp = client.delete(f"/projects/{project_id}", headers=alice)
    assert resp.status_code == 200
    assert resp.json()["deleted_project"] == project_id

    resp = client.get(f"/projects/{project_id}", headers=alice)
    assert resp.status_code == 404


def test_project_is_forbidden_for_a_stranger(client, alice, bob):
    project = create_project(client, alice)

    resp = client.get(f"/projects/{project['id']}", headers=bob)
    assert resp.status_code == 403


def test_collaborator_can_read_the_project(client, alice, bob):
    project = create_project(client, alice, collaborators=[collaborator(BOB)])

    resp = client.get(f"/projects/{project['id']}", headers=bob)
    assert resp.status_code == 200


def test_endpoints_require_authentication(client):
    resp = client.get("/projects")
    # FastAPI 0.116 answers 403 for a missing bearer header, newer versions 401.
    assert resp.status_code in (401, 403)


def test_a_collaborator_cannot_delete_the_project(client, alice, bob):
    project = create_project(client, alice, collaborators=[collaborator(BOB)])

    resp = client.delete(f"/projects/{project['id']}", headers=bob)

    assert resp.status_code == 403
    assert client.get(f"/projects/{project['id']}", headers=alice).status_code == 200


def test_garbage_token_returns_401(client):
    resp = client.get("/projects", headers={"Authorization": "Bearer not-a-jwt"})
    assert resp.status_code == 401


def test_expired_token_returns_401(client):
    token = make_token(ALICE, expires_in=timedelta(minutes=-1))
    resp = client.get("/projects", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_unknown_project_returns_404(client, alice):
    resp = client.get(f"/projects/{uuid.uuid4()}", headers=alice)
    assert resp.status_code == 404


def test_adding_a_collaborator_grants_access(client, alice, bob):
    project = create_project(client, alice)
    assert client.get(f"/projects/{project['id']}", headers=bob).status_code == 403

    client.patch(
        f"/projects/{project['id']}",
        headers=alice,
        json={"collaborators": [collaborator(BOB)]},
    )

    assert client.get(f"/projects/{project['id']}", headers=bob).status_code == 200


def test_removing_all_collaborators_revokes_their_access(client, alice, bob):
    project = create_project(client, alice, collaborators=[collaborator(BOB)])

    resp = client.patch(
        f"/projects/{project['id']}",
        headers=alice,
        json={"collaborators": []},
    )

    assert resp.status_code == 200
    assert client.get(f"/projects/{project['id']}", headers=bob).status_code == 403


def test_the_owner_is_the_authenticated_user_not_the_request_body(client, alice, bob):
    # Bob claims Alice is the admin; the server must ignore that.
    project = create_project(client, bob, owner_id=ALICE)

    assert project["owner_id"] == BOB
    assert client.get(f"/projects/{project['id']}", headers=alice).status_code == 403


def test_projects_from_before_permissions_existed_still_work(client, bob, mongo_db):
    mongo_db["projects"].insert_one(
        {
            "_id": "legacy-project",
            "owner_id": ALICE,
            "name": "Legacy",
            "description": "",
            "collaborators": [
                {"user_id": BOB, "role": "dev", "hourly_rate": 1.0}
            ],  # no "permission"
            "cost": 0.0,
            "page_ids": [],
        }
    )

    resp = client.get("/projects/legacy-project", headers=bob)

    assert resp.status_code == 200
    assert resp.json()["collaborators"][0]["permission"] == "editor"
