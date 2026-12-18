import asyncio
import logging
from typing import Dict, List, Literal

from fastapi import WebSocket
from pydantic import BaseModel, TypeAdapter, ValidationError

logger = logging.getLogger(__name__)

# A slow client must not hold up the HTTP request that triggered the event.
SEND_TIMEOUT = 2.0


class WSJobUpdated(BaseModel):
    """A background job changed state. For the result, clients read GET /jobs/{id}."""

    type: Literal["job_updated"]
    job_id: str
    status: str
    progress: int
    project_id: str | None = None
    error: str | None = None


class WSOperation(BaseModel):
    """The shape of every event we send (for stability and security)."""

    operation: Literal["create", "edit", "delete", "move"]
    category: Literal["projects", "pages", "boards", "tasks"]
    content: dict


# Every message the hub is willing to send.
_MESSAGE = TypeAdapter(WSOperation | WSJobUpdated)


class WSHub:
    """WebSocket rooms: one per project, and one per user."""

    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    def join_room(self, room: str, websocket: WebSocket) -> None:
        """Registers an accepted and authenticated connection in the room."""
        self.active_connections.setdefault(room, []).append(websocket)

    def disconnect_from_room(self, room: str, websocket: WebSocket):
        """Removes a connection from the room and deletes the room if it is empty."""
        if room in self.active_connections:
            if websocket in self.active_connections[room]:
                self.active_connections[room].remove(websocket)
            if not self.active_connections[room]:
                self.active_connections.pop(room)

    async def broadcast(self, room: str, message: dict) -> None:
        """Sends an event to everyone in the room. Best effort: never raises.

        This runs AFTER the change has been saved, so a dead or slow connection
        must not turn a successful request into an error.
        """
        try:
            payload = _MESSAGE.validate_python(message).model_dump()
        except ValidationError:
            logger.exception("Refusing to broadcast a malformed event: %r", message)
            return

        # A copy: clients may leave while we are sending.
        connections = list(self.active_connections.get(room, []))
        # All at once, so one slow client does not delay the others.
        await asyncio.gather(*(self._send(room, ws, payload) for ws in connections))

    async def _send(self, room: str, websocket: WebSocket, payload: dict) -> None:
        try:
            await asyncio.wait_for(websocket.send_json(payload), timeout=SEND_TIMEOUT)
        except Exception:
            # An isolation boundary: one bad client must not affect the others
            # or the request. Log it and forget the connection.
            logger.warning(
                "Dropping a WebSocket connection that cannot receive events",
                exc_info=True,
            )
            self.disconnect_from_room(room, websocket)


def user_room(user_id: int) -> str:
    """The room of one user's own connection (jobs have no project yet)."""
    return f"user:{user_id}"
