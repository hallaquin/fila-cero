import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, Float, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now() -> datetime:
    return datetime.now()


class TicketStatus(str, enum.Enum):
    WAITING = "WAITING"
    UPCOMING = "UPCOMING"  # within ALERT_TICKETS_BEFORE of being called
    CALLED = "CALLED"  # being served at a counter
    SERVED = "SERVED"
    ABSENT = "ABSENT"
    CANCELLED = "CANCELLED"


ACTIVE_STATUSES = (TicketStatus.WAITING, TicketStatus.UPCOMING, TicketStatus.CALLED)
QUEUED_STATUSES = (TicketStatus.WAITING, TicketStatus.UPCOMING)


counter_services = Table(
    "counter_services",
    Base.metadata,
    Column("counter_id", ForeignKey("counters.id"), primary_key=True),
    Column("service_id", ForeignKey("services.id"), primary_key=True),
)


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(255), default="")
    prefix: Mapped[str] = mapped_column(String(3), unique=True)
    avg_minutes: Mapped[float] = mapped_column(Float, default=5)

    counters: Mapped[list["Counter"]] = relationship(
        secondary=counter_services, back_populates="services"
    )


class Counter(Base):
    """A service window ("taquilla")."""

    __tablename__ = "counters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    services: Mapped[list[Service]] = relationship(
        secondary=counter_services, back_populates="counters"
    )


class Ticket(Base):
    __tablename__ = "tickets"

    # UUID doubles as the citizen's private link (/ticket/<id>), so it must not be guessable.
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(10), index=True)
    number: Mapped[int] = mapped_column(Integer)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    counter_id: Mapped[int | None] = mapped_column(ForeignKey("counters.id"), nullable=True)

    document_type: Mapped[str] = mapped_column(String(10))  # CEDULA | RIF
    document_id: Mapped[str] = mapped_column(String(20), index=True)  # V-12345678 | J-12345678-9
    name: Mapped[str] = mapped_column(String(100))
    pin_hash: Mapped[str] = mapped_column(String(255))
    contact_channel: Mapped[str] = mapped_column(String(20), default="web")
    contact: Mapped[str] = mapped_column(String(100), default="")

    status: Mapped[TicketStatus] = mapped_column(Enum(TicketStatus), default=TicketStatus.WAITING)
    times_called: Mapped[int] = mapped_column(Integer, default=0)
    # "I am running late": keeps its place but is skipped until the citizen says they arrived.
    on_hold: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    called_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    service: Mapped[Service] = relationship()
    counter: Mapped[Counter | None] = relationship()


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey("tickets.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # UPCOMING | CALLED | RECALLED
    message: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str] = mapped_column(String(255))


class OperatorSession(Base):
    __tablename__ = "operator_sessions"

    # Only the SHA-256 of the token is stored, so a DB leak does not expose live sessions.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    counter_id: Mapped[int] = mapped_column(ForeignKey("counters.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    counter: Mapped[Counter] = relationship()
