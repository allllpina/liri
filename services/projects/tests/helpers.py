"""Small helpers shared by the tests (token minting and entity builders)."""

import asyncio
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from jose import jwt
from starlette.websockets import WebSocketDisconnect

JWT_KEY = "test-jwt-key-not-a-real-secret-0123456789"
ALGORITHM = "HS256"

ALICE = 1
BOB = 2
CAROL = 3


class FakeSocket:
    """Stands in for a WebSocket connection in hub tests."""

    def __init__(self, fail: bool = False, delay: float = 0.0):
        self.fail = fail
        self.delay = delay
        self.received: list[dict] = []

    async def send_json(self, message: dict) -> None:
        if self.fail:
            raise RuntimeError("Cannot call send once close message sent")
        if self.delay:
            await asyncio.sleep(self.delay)
        self.received.append(message)


def make_token(
    user_id: int, username: str = "user", expires_in: timedelta = timedelta(hours=1)
) -> str:
    """Mint a JWT with the same payload shape the auth service produces."""
    payload = {
        "sub": username,
        "user_data": {"id": user_id, "username": username},
        "exp": datetime.now(UTC) + expires_in,
    }
    return jwt.encode(payload, JWT_KEY, algorithm=ALGORITHM)


def auth_headers(user_id: int) -> dict:
    return {"Authorization": f"Bearer {make_token(user_id)}"}


def collaborator(
    user_id: int,
    hourly_rate: float = 10.0,
    role: str = "developer",
    permission: str = "editor",
) -> dict:
    return {
        "user_id": user_id,
        "role": role,
        "hourly_rate": hourly_rate,
        "permission": permission,
    }


# NOTE: HTTP responses use the "_id" alias (FastAPI serializes by alias),
# while WebSocket messages use model_dump() and therefore carry "id".


def create_project(client, headers, name="Project", owner_id=ALICE, collaborators=None):
    resp = client.post(
        "/projects",
        headers=headers,
        json={"owner_id": owner_id, "name": name, "collaborators": collaborators or []},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_page(client, headers, project_id, name="Page"):
    resp = client.post(
        f"/projects/{project_id}/pages", headers=headers, json={"name": name}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_board(client, headers, page_id, name="Board"):
    resp = client.post(f"/pages/{page_id}/boards", headers=headers, json={"name": name})
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_task(client, headers, board_id, name="Task", **extra):
    resp = client.post(
        f"/boards/{board_id}/tasks", headers=headers, json={"name": name, **extra}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@contextmanager
def project_socket(client, project_id, token):
    """A WebSocket authenticated the way the frontend does it: the token travels
    in the first message, never in the URL. Yields once the server has confirmed
    the subscription."""
    with client.websocket_connect(f"/ws/projects/{project_id}") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json() == {"type": "ready"}
        yield ws


def expect_rejected(client, project_id, first_message=None):
    """Connect, optionally send a first message, and expect the server to close with 1008."""
    with client.websocket_connect(f"/ws/projects/{project_id}") as ws:
        if first_message is not None:
            ws.send_json(first_message)
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_json()
    assert exc_info.value.code == 1008
