"""Queue business rules. Functions only touch the DB; notifications are handled by the caller."""
import math
from datetime import datetime, time

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import ALERT_TICKETS_BEFORE
from .models import (
    ACTIVE_STATUSES,
    QUEUED_STATUSES,
    Counter,
    Service,
    Ticket,
    TicketStatus,
    now,
)
from .security import hash_password, verify_password
from .schemas import Board, BoardCall, ServiceOut, ServiceWithQueue, TicketCreate, TicketView


class QueueError(Exception):
    def __init__(self, message: str, status_code: int = 400, ticket_id: str | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.ticket_id = ticket_id


def find_active_ticket(db: Session, document_id: str, service_id: int) -> Ticket | None:
    return db.scalar(
        select(Ticket).where(
            Ticket.document_id == document_id,
            Ticket.service_id == service_id,
            Ticket.status.in_(ACTIVE_STATUSES),
        )
    )


def create_ticket(db: Session, data: TicketCreate) -> Ticket:
    service = db.get(Service, data.service_id)
    if not service:
        raise QueueError("Servicio no encontrado", 404)

    existing = find_active_ticket(db, data.document_id, service.id)
    if existing:
        # The private link is only given back to whoever knows the ticket's PIN.
        owner = verify_password(data.pin, existing.pin_hash)
        raise QueueError(
            "Ya existe un turno activo para este documento en este servicio",
            409,
            ticket_id=existing.id if owner else None,
        )

    # Numbering restarts every day per service: A-001, A-002, ...
    start_of_day = datetime.combine(now().date(), time.min)
    last_number = db.scalar(
        select(func.max(Ticket.number)).where(
            Ticket.service_id == service.id, Ticket.created_at >= start_of_day
        )
    ) or 0
    number = last_number + 1

    ticket = Ticket(
        code=f"{service.prefix}-{number:03d}",
        number=number,
        service_id=service.id,
        document_type=data.document_type,
        document_id=data.document_id,
        name=data.name,
        pin_hash=hash_password(data.pin),
        contact_channel=data.contact_channel,
        contact=data.contact.strip(),
    )
    db.add(ticket)
    db.commit()
    return ticket


def queued_tickets(db: Session, service_ids: list[int]) -> list[Ticket]:
    """Tickets waiting to be called, in call order (oldest first)."""
    return list(
        db.scalars(
            select(Ticket)
            .where(Ticket.service_id.in_(service_ids), Ticket.status.in_(QUEUED_STATUSES))
            .order_by(Ticket.created_at, Ticket.number)
        )
    )


def people_ahead(db: Session, ticket: Ticket) -> int:
    if ticket.status not in QUEUED_STATUSES:
        return 0
    return db.scalar(
        select(func.count()).select_from(Ticket).where(
            Ticket.service_id == ticket.service_id,
            Ticket.status.in_(QUEUED_STATUSES),
            Ticket.created_at < ticket.created_at,
            Ticket.on_hold.is_(False),  # those running late are being passed
        )
    ) or 0


def ready_tickets(db: Session, service_ids: list[int]) -> list[Ticket]:
    """The queue without those running late."""
    return [t for t in queued_tickets(db, service_ids) if not t.on_hold]


def set_hold(db: Session, ticket: Ticket, on_hold: bool) -> Ticket:
    """Like at the supermarket: let others pass while running late, without losing the place.

    The request time never changes, so on arriving the citizen is again ahead of everyone who
    asked later, and several people who are late keep their original order among themselves.
    """
    if ticket.status not in QUEUED_STATUSES:
        raise QueueError("Solo se puede hacer mientras espera", 409)
    if ticket.on_hold != on_hold:
        ticket.on_hold = on_hold
        ticket.status = TicketStatus.WAITING  # so the proximity alert is sent again in due time
        db.commit()
    return ticket


def average_service_minutes(db: Session, service: Service) -> float:
    """Mean duration of the last 10 attentions; falls back to the service default."""
    recent = db.execute(
        select(Ticket.called_at, Ticket.finished_at)
        .where(
            Ticket.service_id == service.id,
            Ticket.status == TicketStatus.SERVED,
            Ticket.called_at.is_not(None),
            Ticket.finished_at.is_not(None),
        )
        .order_by(Ticket.finished_at.desc())
        .limit(10)
    ).all()
    if not recent:
        return service.avg_minutes
    total = sum((f - c).total_seconds() for c, f in recent)
    return max(total / len(recent) / 60, 0.5)


def estimated_wait(db: Session, ticket: Ticket, ahead: int) -> int:
    if ticket.status not in QUEUED_STATUSES:
        return 0
    service = ticket.service
    active_counters = sum(1 for c in service.counters if c.active) or 1
    return math.ceil((ahead + 1) * average_service_minutes(db, service) / active_counters)


def now_serving(db: Session, service_id: int) -> str | None:
    return db.scalar(
        select(Ticket.code)
        .where(Ticket.service_id == service_id, Ticket.called_at.is_not(None))
        .order_by(Ticket.called_at.desc())
        .limit(1)
    )


def ticket_view(db: Session, ticket: Ticket) -> TicketView:
    ahead = people_ahead(db, ticket)
    return TicketView(
        id=ticket.id,
        code=ticket.code,
        name=ticket.name,
        status=ticket.status,
        service=ServiceOut.model_validate(ticket.service),
        counter_name=ticket.counter.name if ticket.counter else None,
        people_ahead=ahead,
        estimated_wait_minutes=estimated_wait(db, ticket, ahead),
        now_serving=now_serving(db, ticket.service_id),
        times_called=ticket.times_called,
        on_hold=ticket.on_hold,
        created_at=ticket.created_at,
        called_at=ticket.called_at,
    )


def mark_upcoming(db: Session) -> list[Ticket]:
    """Flag tickets that just entered the alert window. Returns the newly flagged ones."""
    flagged = []
    for service in db.scalars(select(Service)):
        for position, ticket in enumerate(ready_tickets(db, [service.id])):
            if position > ALERT_TICKETS_BEFORE:
                break
            if ticket.status == TicketStatus.WAITING:
                ticket.status = TicketStatus.UPCOMING
                flagged.append(ticket)
    db.commit()
    return flagged


def current_ticket(db: Session, counter: Counter) -> Ticket | None:
    return db.scalar(
        select(Ticket).where(Ticket.counter_id == counter.id, Ticket.status == TicketStatus.CALLED)
    )


def call_next(db: Session, counter: Counter) -> Ticket:
    if current_ticket(db, counter):
        raise QueueError("Cierre el turno actual (atendido o ausente) antes de llamar al siguiente", 409)

    queue = ready_tickets(db, [s.id for s in counter.services])
    if not queue:
        raise QueueError("No hay turnos en espera para esta taquilla", 404)

    # Endpoints run on a single event loop with no await between this read and the
    # commit, so two counters cannot grab the same ticket.
    ticket = queue[0]
    ticket.status = TicketStatus.CALLED
    ticket.counter_id = counter.id
    ticket.called_at = now()
    ticket.times_called = 1
    db.commit()
    return ticket


def require_current(db: Session, counter: Counter) -> Ticket:
    ticket = current_ticket(db, counter)
    if not ticket:
        raise QueueError("La taquilla no tiene un turno en atención", 409)
    return ticket


def recall(db: Session, counter: Counter) -> Ticket:
    ticket = require_current(db, counter)
    ticket.times_called += 1
    db.commit()
    return ticket


def finish(db: Session, counter: Counter, status: TicketStatus) -> Ticket:
    ticket = require_current(db, counter)
    ticket.status = status
    ticket.finished_at = now()
    db.commit()
    return ticket


def cancel(db: Session, ticket: Ticket) -> Ticket:
    if ticket.status not in QUEUED_STATUSES:
        raise QueueError("Solo se pueden cancelar turnos en espera", 409)
    ticket.status = TicketStatus.CANCELLED
    ticket.finished_at = now()
    db.commit()
    return ticket


def services_with_queue(db: Session) -> list[ServiceWithQueue]:
    def count(on_hold: bool) -> dict[int, int]:
        return dict(
            db.execute(
                select(Ticket.service_id, func.count())
                .where(Ticket.status.in_(QUEUED_STATUSES), Ticket.on_hold.is_(on_hold))
                .group_by(Ticket.service_id)
            ).all()
        )

    waiting, late = count(False), count(True)
    return [
        ServiceWithQueue(**ServiceOut.model_validate(s).model_dump(),
                         waiting=waiting.get(s.id, 0), on_hold=late.get(s.id, 0))
        for s in db.scalars(select(Service).order_by(Service.prefix))
    ]


def board(db: Session, limit: int = 8) -> Board:
    calls = db.scalars(
        select(Ticket)
        .where(Ticket.called_at.is_not(None), Ticket.counter_id.is_not(None))
        .order_by(Ticket.called_at.desc())
        .limit(limit)
    )
    return Board(
        recent_calls=[
            BoardCall(
                code=t.code,
                counter_name=t.counter.name,
                service_name=t.service.name,
                status=t.status,
                called_at=t.called_at,
            )
            for t in calls
        ],
        services=services_with_queue(db),
    )
