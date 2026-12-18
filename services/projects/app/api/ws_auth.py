import asyncio

from fastapi import WebSocket, WebSocketDisconnect

from app.core.security import decode_jwt_token

AUTH_TIMEOUT = 5.0  # seconds a new connection has to identify itself


async def authenticate_websocket(websocket: WebSocket) -> int | None:
    """The first message must be {"type": "auth", "token": "<access JWT>"}.

    Returns the user id, or None for anything else (bad token, wrong first
    message, silence, a client that left).
    """
    try:
        message = await asyncio.wait_for(websocket.receive_json(), timeout=AUTH_TIMEOUT)
        if message.get("type") != "auth":
            return None
        return decode_jwt_token(message["token"])["user_data"]["id"]
    except (
        asyncio.TimeoutError,
        WebSocketDisconnect,
        ValueError,  # invalid token, or text that is not JSON
        KeyError,  # no "token" / "user_data"
        TypeError,
        AttributeError,  # the JSON was not an object
    ):
        return None
