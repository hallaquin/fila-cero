from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import ACTIVE_STATUSES, Notification, Ticket
from ..notifier import on_queue_changed
from ..queue_service import cancel, create_ticket, ticket_view
from ..realtime import manager
from ..schemas import NotificationOut, TicketCreate, TicketView

router = APIRouter(prefix="/api/tickets", tags=["Ciudadano"])


def get_ticket(db: Session, ticket_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(404, "Turno no encontrado")
    return ticket


@router.post("", response_model=TicketView, status_code=201,
             responses={409: {"description": "Ya existe un turno activo; incluye ticket_id"}})
async def request_ticket(data: TicketCreate, db: Session = Depends(get_db)):
    """Request a ticket. Returns code, position and estimated wait."""
    ticket = create_ticket(db, data)
    await on_queue_changed(db)
    db.refresh(ticket)
    return ticket_view(db, ticket)


@router.get("", response_model=list[TicketView])
def find_by_national_id(national_id: str = Query(min_length=5), db: Session = Depends(get_db)):
    """Recover active tickets by national ID (e.g. after losing the link or connection)."""
    digits = "".join(c for c in national_id if c.isdigit())
    tickets = db.scalars(
        select(Ticket)
        .where(Ticket.national_id == digits, Ticket.status.in_(ACTIVE_STATUSES))
        .order_by(Ticket.created_at)
    )
    return [ticket_view(db, t) for t in tickets]


@router.get("/{ticket_id}", response_model=TicketView)
def get_status(ticket_id: str, db: Session = Depends(get_db)):
    return ticket_view(db, get_ticket(db, ticket_id))


@router.get("/{ticket_id}/notifications", response_model=list[NotificationOut])
def list_notifications(ticket_id: str, db: Session = Depends(get_db)):
    get_ticket(db, ticket_id)
    return db.scalars(
        select(Notification).where(Notification.ticket_id == ticket_id).order_by(Notification.id)
    ).all()


@router.post("/{ticket_id}/cancel", response_model=TicketView)
async def cancel_ticket(ticket_id: str, db: Session = Depends(get_db)):
    ticket = cancel(db, get_ticket(db, ticket_id))
    await on_queue_changed(db)
    return ticket_view(db, ticket)


ws_router = APIRouter()


@ws_router.websocket("/ws/tickets/{ticket_id}")
async def ticket_socket(ws: WebSocket, ticket_id: str):
    channel = f"ticket:{ticket_id}"
    with SessionLocal() as db:
        ticket = db.get(Ticket, ticket_id)
        if not ticket:
            await ws.close(code=4404)
            return
        await manager.connect(channel, ws)
        # Send current state right away so a reconnecting client is up to date.
        await ws.send_json({"type": "status", "data": ticket_view(db, ticket).model_dump(mode="json")})
    try:
        while True:
            await ws.receive_text()  # keeps the connection open; clients may send pings
    except WebSocketDisconnect:
        manager.disconnect(channel, ws)
