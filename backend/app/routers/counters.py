from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import current_session
from ..database import get_db
from ..models import Counter, OperatorSession, TicketStatus
from ..notifier import on_queue_changed
from ..queue_service import call_next, current_ticket, finish, recall, services_with_queue
from ..schemas import CounterDetail, CounterOut, TicketOperatorView

router = APIRouter(prefix="/api/counters", tags=["Taquillas"])
operator = APIRouter(prefix="/api/operator", tags=["Operador"])


def counter_detail(db: Session, counter: Counter) -> CounterDetail:
    ids = {s.id for s in counter.services}
    current = current_ticket(db, counter)
    return CounterDetail(
        counter=CounterOut.model_validate(counter),
        current=TicketOperatorView.model_validate(current) if current else None,
        queue=[s for s in services_with_queue(db) if s.id in ids],
    )


def session_counter(
    session: OperatorSession = Depends(current_session), db: Session = Depends(get_db)
) -> Counter:
    # The counter comes from the session, so an operator can only act on their own counter.
    return db.get(Counter, session.counter_id)


@router.get("", response_model=list[CounterOut])
def list_counters(db: Session = Depends(get_db)):
    """Public: used by the login screen to pick a counter."""
    return db.scalars(select(Counter).where(Counter.active).order_by(Counter.id)).all()


@operator.get("/counter", response_model=CounterDetail)
def get_my_counter(counter: Counter = Depends(session_counter), db: Session = Depends(get_db)):
    return counter_detail(db, counter)


@operator.post("/call-next", response_model=CounterDetail)
async def call_next_ticket(counter: Counter = Depends(session_counter), db: Session = Depends(get_db)):
    ticket = call_next(db, counter)
    await on_queue_changed(db, ticket, "CALLED")
    return counter_detail(db, counter)


@operator.post("/recall", response_model=CounterDetail)
async def recall_ticket(counter: Counter = Depends(session_counter), db: Session = Depends(get_db)):
    ticket = recall(db, counter)
    await on_queue_changed(db, ticket, "RECALLED")
    return counter_detail(db, counter)


@operator.post("/serve", response_model=CounterDetail)
async def mark_served(counter: Counter = Depends(session_counter), db: Session = Depends(get_db)):
    finish(db, counter, TicketStatus.SERVED)
    await on_queue_changed(db)
    return counter_detail(db, counter)


@operator.post("/absent", response_model=CounterDetail)
async def mark_absent(counter: Counter = Depends(session_counter), db: Session = Depends(get_db)):
    finish(db, counter, TicketStatus.ABSENT)
    await on_queue_changed(db)
    return counter_detail(db, counter)
