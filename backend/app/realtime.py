"""WebSocket channels.

- "board": public screen and operator panels; receives the full board on every change.
- "ticket:<id>": one citizen's ticket; receives its status and notifications.
"""
import logging

from fastapi import WebSocket

from .config import WS_MAX_PER_IP
from .database import SessionLocal
from .models import Ticket
from .queue_service import board, ticket_view

log = logging.getLogger("filacero.realtime")


class ConnectionManager:
    def __init__(self) -> None:
        self.channels: dict[str, set[WebSocket]] = {}
        self.owners: dict[WebSocket, str] = {}  # socket -> client IP

    async def connect(self, channel: str, ws: WebSocket) -> bool:
        """False if this IP already has too many open connections."""
        ip = ws.client.host if ws.client else "unknown"
        if sum(1 for owner in self.owners.values() if owner == ip) >= WS_MAX_PER_IP:
            await ws.close(code=1013)  # try again later
            return False
        self.owners[ws] = ip
        await ws.accept()
        self.channels.setdefault(channel, set()).add(ws)
        return True

    def disconnect(self, channel: str, ws: WebSocket) -> None:
        self.owners.pop(ws, None)
        sockets = self.channels.get(channel)
        if sockets:
            sockets.discard(ws)
            if not sockets:
                del self.channels[channel]

    async def send(self, channel: str, message: dict) -> None:
        for ws in list(self.channels.get(channel, ())):
            try:
                await ws.send_json(message)
            except Exception:
                self.disconnect(channel, ws)

    def ticket_channels(self) -> list[str]:
        return [c for c in self.channels if c.startswith("ticket:")]


manager = ConnectionManager()


async def publish_changes() -> None:
    """Push fresh state to every connected client. Called after each queue mutation."""
    with SessionLocal() as db:
        await manager.send("board", {"type": "board", "data": board(db).model_dump(mode="json")})
        for channel in manager.ticket_channels():
            ticket = db.get(Ticket, channel.removeprefix("ticket:"))
            if ticket:
                await manager.send(
                    channel,
                    {"type": "status", "data": ticket_view(db, ticket).model_dump(mode="json")},
                )
