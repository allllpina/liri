import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.routers import user_socket
from app.realtime.hub import WSHub, user_room
from tests.helpers import ALICE, make_token


@pytest.fixture
def socket_app():
    """Only this router and a hub: the user socket needs nothing else."""
    app = FastAPI()
    app.state.SOCKETS = WSHub()
    app.include_router(user_socket.router)
    with TestClient(app) as test_client:
        yield app, test_client


def test_an_authenticated_user_joins_their_own_room(socket_app):
    app, client = socket_app
    hub = app.state.SOCKETS

    with client.websocket_connect("/ws/user") as ws:
        ws.send_json({"type": "auth", "token": make_token(ALICE)})
        assert ws.receive_json() == {"type": "ready"}
        assert len(hub.active_connections[user_room(ALICE)]) == 1

    assert user_room(ALICE) not in hub.active_connections  # left with the client


@pytest.mark.parametrize(
    "first_message",
    [
        {"type": "auth", "token": "not-a-jwt"},
        {"type": "auth"},
        {"type": "hello"},
    ],
)
def test_the_user_socket_rejects_a_bad_first_message(socket_app, first_message):
    _, client = socket_app
    with client.websocket_connect("/ws/user") as ws:
        ws.send_json(first_message)
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_json()
    assert exc_info.value.code == 1008
