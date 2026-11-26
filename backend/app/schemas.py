from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import TicketStatus


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    prefix: str


class ServiceWithQueue(ServiceOut):
    waiting: int


class CounterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    active: bool
    services: list[ServiceOut]


class TicketCreate(BaseModel):
    service_id: int
    national_id: str = Field(min_length=5, max_length=15, examples=["12345678"])
    name: str = Field(min_length=2, max_length=100)
    contact_channel: Literal["web", "telegram", "email"] = "web"
    contact: str = Field(default="", max_length=100)

    @field_validator("national_id")
    @classmethod
    def digits_only(cls, v: str) -> str:
        # Accept "V-12.345.678" and similar formats.
        digits = "".join(c for c in v if c.isdigit())
        if not 5 <= len(digits) <= 10:
            raise ValueError("La cédula debe tener entre 5 y 10 dígitos")
        return digits

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return " ".join(v.split())


class TicketView(BaseModel):
    """What the citizen sees about their own ticket."""

    id: str
    code: str
    name: str
    status: TicketStatus
    service: ServiceOut
    counter_name: str | None
    people_ahead: int
    estimated_wait_minutes: int
    now_serving: str | None
    times_called: int
    created_at: datetime
    called_at: datetime | None


class TicketOperatorView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    national_id: str
    status: TicketStatus
    service: ServiceOut
    times_called: int
    called_at: datetime | None


class CounterDetail(BaseModel):
    counter: CounterOut
    current: TicketOperatorView | None
    queue: list[ServiceWithQueue]


class BoardCall(BaseModel):
    code: str
    counter_name: str
    service_name: str
    status: TicketStatus
    called_at: datetime


class Board(BaseModel):
    """Public screen data."""

    recent_calls: list[BoardCall]
    services: list[ServiceWithQueue]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: str
    message: str
    created_at: datetime
