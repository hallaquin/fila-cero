from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


DocumentType = Literal["CEDULA", "RIF"]
DocumentPrefix = Literal["V", "E", "J", "G"]

ALLOWED_PREFIXES = {"CEDULA": {"V", "E"}, "RIF": {"V", "E", "J", "G"}}


class Document(BaseModel):
    """Venezuelan ID: cédula (V/E) or RIF (V/E/J/G)."""

    document_type: DocumentType
    document_prefix: DocumentPrefix
    document_number: str = Field(max_length=20, examples=["12345678"])

    @model_validator(mode="after")
    def validate_document(self):
        if self.document_prefix not in ALLOWED_PREFIXES[self.document_type]:
            raise ValueError(f"Prefijo {self.document_prefix} no válido para {self.document_type}")
        # Accept "12.345.678", "J-12345678-9" and similar formats.
        digits = "".join(c for c in self.document_number if c.isdigit())
        if self.document_type == "CEDULA" and not 5 <= len(digits) <= 9:
            raise ValueError("La cédula debe tener entre 5 y 9 dígitos")
        if self.document_type == "RIF" and len(digits) != 9:
            raise ValueError("El RIF debe tener 9 dígitos (ej. 12345678-9)")
        self.document_number = digits
        return self

    @property
    def document_id(self) -> str:
        n = self.document_number
        if self.document_type == "RIF":
            return f"{self.document_prefix}-{n[:8]}-{n[8]}"
        return f"{self.document_prefix}-{n}"


class DocumentWithPin(Document):
    pin: str = Field(max_length=4, examples=["4821"])

    @field_validator("pin")
    @classmethod
    def four_digits(cls, v: str) -> str:
        if len(v) != 4 or not v.isdigit():
            raise ValueError("El PIN debe tener 4 dígitos")
        return v


class TicketCreate(DocumentWithPin):
    service_id: int
    name: str = Field(min_length=2, max_length=100)
    contact_channel: Literal["web", "telegram", "email"] = "web"
    contact: str = Field(default="", max_length=100)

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
    document_type: str
    document_id: str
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
