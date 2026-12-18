from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.ws_auth import authenticate_websocket
from app.realtime.hub import user_room

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/user")
async def user_socket(websocket: WebSocket):
    """The user's own channel: it carries events that belong to the user, not to
    a project (for now: job_updated)."""
    hub = websocket.app.state.SOCKETS
    await websocket.accept()

    user_id = await authenticate_websocket(websocket)
    if user_id is None:
        await websocket.close(code=1008, reason="Access Denied")
        return

    room = user_room(user_id)
    hub.join_room(room, websocket)  # registered BEFORE "ready": no event can slip past
    try:
        await websocket.send_json({"type": "ready"})
        while True:
            await websocket.receive_text()  # we only push; client messages are ignored
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect_from_room(room, websocket)
