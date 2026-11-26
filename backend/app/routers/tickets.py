from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import ACTIVE_STATUSES, Notification, Ticket
from ..notifier import on_queue_changed
from ..queue_service import QueueError, cancel, create_ticket, ticket_view
from ..rate_limit import check_pin_allowed, check_ticket_limit, failed_login_limiter
from ..realtime import manager
from ..schemas import DocumentWithPin, NotificationOut, TicketCreate, TicketView
from ..security import verify_password

router = APIRouter(prefix="/api/tickets", tags=["Ciudadano"])


def get_ticket(db: Session, ticket_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(404, "Turno no encontrado")
    return ticket


@router.post("", response_model=TicketView, status_code=201,
             dependencies=[Depends(check_ticket_limit)],
             responses={409: {"description": "Ya existe un turno activo; incluye ticket_id"},
                        429: {"description": "Límite de solicitudes alcanzado"}})
async def request_ticket(data: TicketCreate, request: Request, db: Session = Depends(get_db)):
    """Request a ticket. Returns code, position and estimated wait."""
    pin_keys = check_pin_allowed(request, data.document_id)
    try:
        ticket = create_ticket(db, data)
    except QueueError as e:
        if e.status_code == 409 and not e.ticket_id:  # wrong PIN for an existing ticket
            for key in pin_keys:
                failed_login_limiter.add(key)
        raise
    await on_queue_changed(db)
    db.refresh(ticket)
    return ticket_view(db, ticket)


@router.post("/lookup", response_model=list[TicketView])
def lookup(data: DocumentWithPin, request: Request, db: Session = Depends(get_db)):
    """Recover active tickets with document + PIN (e.g. after losing the link or connection)."""
    pin_keys = check_pin_allowed(request, data.document_id)
    active = db.scalars(
        select(Ticket)
        .where(Ticket.document_id == data.document_id, Ticket.status.in_(ACTIVE_STATUSES))
        .order_by(Ticket.created_at)
    )
    tickets = [t for t in active if verify_password(data.pin, t.pin_hash)]
    if not tickets:
        for key in pin_keys:
            failed_login_limiter.add(key)
        # Same answer whether the document has a ticket or not.
        raise HTTPException(401, "Documento o PIN incorrectos")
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
