import re
import unicodedata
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
    on_hold: int = 0  # running late, not counted in `waiting`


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
        # Accept "12.345.678", "J-12345678-9" and similar formats, and nothing else.
        number = self.document_number.strip().upper().removeprefix(self.document_prefix)
        if not re.fullmatch(r"[0-9. \-]*", number):
            raise ValueError("El documento solo lleva números")
        digits = re.sub(r"[^0-9]", "", number)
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


class PinIn(BaseModel):
    """Changing a ticket asks for its PIN: having the link is not enough."""

    pin: str = Field(max_length=4, examples=["4821"])


class DocumentWithPin(Document):
    pin: str = Field(max_length=4, examples=["4821"])

    @field_validator("pin")
    @classmethod
    def four_digits(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9]{4}", v):
            raise ValueError("El PIN debe tener 4 dígitos")
        return v


class TicketCreate(DocumentWithPin):
    service_id: int
    name: str = Field(max_length=100)
    contact_channel: Literal["web", "telegram", "email"] = "web"
    contact: str = Field(default="", max_length=100)

    @field_validator("name")
    @classmethod
    def person_name(cls, v: str) -> str:
        v = " ".join(unicodedata.normalize("NFC", v).split())
        letters = sum(c.isalpha() for c in v)
        if letters < 2 or len(v) > 60 or not all(c.isalpha() or c in " '’.-" for c in v):
            raise ValueError("Escriba su nombre solo con letras")
        return v

    @model_validator(mode="after")
    def valid_contact(self):
        self.contact = self.contact.strip()
        if self.contact_channel == "web":
            self.contact = ""
        elif self.contact_channel == "email":
            if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[A-Za-z]{2,}", self.contact):
                raise ValueError("Revise el correo. Ejemplo: nombre@correo.com")
        elif not re.fullmatch(r"-?[0-9]{5,15}", self.contact):
            raise ValueError("El número de Telegram solo lleva números")
        return self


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
    on_hold: bool  # running late: skipped until they arrive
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
