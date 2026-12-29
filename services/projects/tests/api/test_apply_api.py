from datetime import UTC, datetime

import pytest

from tests.helpers import ALICE


def plan(**changes):
    task = {
        "name": "Sign in",
        "description": "Email and password",
        "tags": ["auth"],
        "requirement_ids": ["r1", "r9"],
    }
    board = {"name": "Login", "tasks": [task, {**task, "name": "Reset"}]}
    pages = [
        {"name": "Accounts", "boards": [board, {"name": "Roles", "tasks": [task]}]},
        {"name": "Reports", "boards": [{"name": "Export", "tasks": [task]}]},
    ]
    return {"name": "FieldOps", "description": "About", "pages": pages} | changes


@pytest.fixture
def job(mongo_db):
    """A finished "document_to_project" job of Alice's."""
    now = datetime.now(UTC)
    mongo_db.jobs.insert_one(
        {
            "_id": "job1",
            "type": "document_to_project",
            "status": "succeeded",
            "user_id": ALICE,
            "result": {"requirements": [{"id": "r1", "text": "Users sign in."}]},
            "created_at": now,
            "updated_at": now,
        }
    )
    return "job1"


def apply(client, headers, job_id="job1", body=None):
    return client.post(
        f"/jobs/{job_id}/apply", headers=headers, json={"plan": body or plan()}
    )


def counts(db):
    names = ("projects", "pages", "boards", "tasks")
    return [db[name].count_documents({}) for name in names]


def test_the_accepted_plan_becomes_a_project_the_user_can_open(client, alice, job):
    resp = apply(client, alice)

    assert resp.status_code == 200
    project = client.get(f"/projects/{resp.json()['project_id']}", headers=alice).json()
    assert (project["name"], project["my_role"]) == ("FieldOps", "owner")
    first, second = [
        client.get(f"/pages/{page_id}", headers=alice).json()
        for page_id in project["page_ids"]
    ]
    assert (first["name"], second["name"]) == ("Accounts", "Reports")
    board = client.get(f"/boards/{first['board_ids'][0]}", headers=alice).json()
    task, other = [
        client.get(f"/tasks/{task_id}", headers=alice).json()
        for task_id in board["task_ids"]
    ]
    assert (task["name"], other["name"]) == ("Sign in", "Reset")
    assert task["description"] == (
        "Email and password\n\nRequirements:\n- Users sign in."
    )
    assert (task["tags"], task["status"], task["priority"]) == (
        ["auth"],
        "not_done",
        None,
    )


def test_applying_twice_gives_the_same_project(client, alice, job, mongo_db):
    first = apply(client, alice).json()
    # A second click must not overwrite what the user has changed since.
    second = apply(client, alice, body=plan(name="Renamed")).json()

    assert first == second
    assert mongo_db.projects.find_one()["name"] == "FieldOps"
    assert counts(mongo_db) == [1, 2, 3, 4]


def test_a_retry_after_a_half_finished_attempt_leaves_no_duplicates(
    client, alice, job, mongo_db
):
    project_id = apply(client, alice).json()["project_id"]
    mongo_db.projects.delete_one({"_id": project_id})  # as if it died before the end

    assert apply(client, alice).json()["project_id"] == project_id
    assert counts(mongo_db) == [1, 2, 3, 4]


def test_only_the_author_can_apply(client, bob, job, mongo_db):
    assert apply(client, bob).status_code == 403
    assert counts(mongo_db) == [0, 0, 0, 0]


@pytest.mark.parametrize(
    ("change", "status"),
    [({"status": "running"}, 400), ({"type": "hello"}, 400)],
)
def test_only_a_finished_proposal_can_be_applied(
    client, alice, job, mongo_db, change, status
):
    mongo_db.jobs.update_one({"_id": job}, {"$set": change})
    assert apply(client, alice).status_code == status
    assert counts(mongo_db) == [0, 0, 0, 0]


def test_an_unknown_job_is_404(client, alice):
    assert apply(client, alice, job_id="nope").status_code == 404


@pytest.mark.parametrize("body", [plan(name="  "), plan(name="x" * 101)])
def test_an_edited_plan_is_validated(client, alice, job, mongo_db, body):
    assert apply(client, alice, body=body).status_code == 422
    assert counts(mongo_db) == [0, 0, 0, 0]
