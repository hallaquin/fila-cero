from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..models import ACTIVE_STATUSES, Notification, Ticket
from ..notifier import on_queue_changed
from ..queue_service import QueueError, cancel, create_ticket, set_hold, ticket_view
from ..rate_limit import check_pin_allowed, failed_login_limiter
from ..realtime import manager
from ..schemas import DocumentWithPin, NotificationOut, PinIn, TicketCreate, TicketView
from ..security import verify_password

router = APIRouter(prefix="/api/tickets", tags=["Ciudadano"])


def get_ticket(db: Session, ticket_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise HTTPException(404, "Turno no encontrado")
    return ticket


@router.post("", response_model=TicketView, status_code=201,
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


def owned_ticket(db: Session, request: Request, ticket_id: str, pin: str) -> Ticket:
    """The ticket, only for whoever knows its PIN. Wrong PINs count towards the lockout."""
    ticket = get_ticket(db, ticket_id)
    pin_keys = check_pin_allowed(request, ticket.document_id)
    if not verify_password(pin, ticket.pin_hash):
        for key in pin_keys:
            failed_login_limiter.add(key)
        raise HTTPException(401, "PIN incorrecto")
    return ticket


PIN_ERRORS = {401: {"description": "PIN incorrecto"}, 409: {"description": "El turno ya no está en espera"},
              429: {"description": "Demasiados intentos de PIN"}}


async def changed(db: Session, ticket: Ticket) -> TicketView:
    await on_queue_changed(db)
    db.refresh(ticket)
    return ticket_view(db, ticket)


@router.post("/{ticket_id}/cancel", response_model=TicketView, responses=PIN_ERRORS)
async def cancel_ticket(ticket_id: str, data: PinIn, request: Request, db: Session = Depends(get_db)):
    return await changed(db, cancel(db, owned_ticket(db, request, ticket_id, data.pin)))


@router.post("/{ticket_id}/hold", response_model=TicketView, responses=PIN_ERRORS)
async def running_late(ticket_id: str, data: PinIn, request: Request, db: Session = Depends(get_db)):
    """Running late: others pass and the place is kept."""
    return await changed(db, set_hold(db, owned_ticket(db, request, ticket_id, data.pin), True))


@router.post("/{ticket_id}/resume", response_model=TicketView, responses=PIN_ERRORS)
async def arrived(ticket_id: str, data: PinIn, request: Request, db: Session = Depends(get_db)):
    """The citizen arrived and can be called again."""
    return await changed(db, set_hold(db, owned_ticket(db, request, ticket_id, data.pin), False))


ws_router = APIRouter()


@ws_router.websocket("/ws/tickets/{ticket_id}")
async def ticket_socket(ws: WebSocket, ticket_id: str):
    channel = f"ticket:{ticket_id}"
    with SessionLocal() as db:
        ticket = db.get(Ticket, ticket_id)
        if not ticket:
            await ws.close(code=4404)
            return
        if not await manager.connect(channel, ws):
            return
        # Send current state right away so a reconnecting client is up to date.
        await ws.send_json({"type": "status", "data": ticket_view(db, ticket).model_dump(mode="json")})
    try:
        while True:
            await ws.receive_text()  # keeps the connection open; clients may send pings
    except WebSocketDisconnect:
        manager.disconnect(channel, ws)
