from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Counter, TicketStatus
from ..notifier import on_queue_changed
from ..queue_service import (
    call_next,
    current_ticket,
    finish,
    get_counter,
    recall,
    services_with_queue,
)
from ..schemas import CounterDetail, CounterOut, TicketOperatorView

router = APIRouter(prefix="/api/counters", tags=["Operador"])


def counter_detail(db: Session, counter: Counter) -> CounterDetail:
    ids = {s.id for s in counter.services}
    current = current_ticket(db, counter)
    return CounterDetail(
        counter=CounterOut.model_validate(counter),
        current=TicketOperatorView.model_validate(current) if current else None,
        queue=[s for s in services_with_queue(db) if s.id in ids],
    )


@router.get("", response_model=list[CounterOut])
def list_counters(db: Session = Depends(get_db)):
    return db.scalars(select(Counter).order_by(Counter.id)).all()


@router.get("/{counter_id}", response_model=CounterDetail)
def get_counter_detail(counter_id: int, db: Session = Depends(get_db)):
    return counter_detail(db, get_counter(db, counter_id))


@router.post("/{counter_id}/call-next", response_model=CounterDetail)
async def call_next_ticket(counter_id: int, db: Session = Depends(get_db)):
    counter = get_counter(db, counter_id)
    ticket = call_next(db, counter)
    await on_queue_changed(db, ticket, "CALLED")
    return counter_detail(db, counter)


@router.post("/{counter_id}/recall", response_model=CounterDetail)
async def recall_ticket(counter_id: int, db: Session = Depends(get_db)):
    counter = get_counter(db, counter_id)
    ticket = recall(db, counter)
    await on_queue_changed(db, ticket, "RECALLED")
    return counter_detail(db, counter)


@router.post("/{counter_id}/serve", response_model=CounterDetail)
async def mark_served(counter_id: int, db: Session = Depends(get_db)):
    counter = get_counter(db, counter_id)
    finish(db, counter, TicketStatus.SERVED)
    await on_queue_changed(db)
    return counter_detail(db, counter)


@router.post("/{counter_id}/absent", response_model=CounterDetail)
async def mark_absent(counter_id: int, db: Session = Depends(get_db)):
    counter = get_counter(db, counter_id)
    finish(db, counter, TicketStatus.ABSENT)
    await on_queue_changed(db)
    return counter_detail(db, counter)
