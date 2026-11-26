"""Sends alerts through the web (WebSocket) and, if configured, Telegram. Email is simulated."""
import logging

import httpx
from sqlalchemy.orm import Session

from .config import TELEGRAM_BOT_TOKEN
from .models import Notification, Ticket
from .queue_service import mark_upcoming, people_ahead
from .realtime import manager, publish_changes

log = logging.getLogger("filacero.notifier")


def build_message(db: Session, ticket: Ticket, kind: str) -> str:
    if kind == "UPCOMING":
        ahead = people_ahead(db, ticket)
        if ahead == 0:
            return f"Su turno {ticket.code} es el siguiente. Acérquese a la oficina."
        persons = "persona" if ahead == 1 else "personas"
        return f"Su turno {ticket.code} está próximo: hay {ahead} {persons} delante. Acérquese a la oficina."
    counter = ticket.counter.name if ticket.counter else "la taquilla"
    if kind == "RECALLED":
        return f"Último llamado: turno {ticket.code}, por favor dirígete a {counter}."
    return f"¡Es su turno! {ticket.code}, diríjase a {counter}."


async def send_telegram(chat_id: str, text: str) -> None:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={"chat_id": chat_id, "text": text},
            )
            r.raise_for_status()
    except httpx.HTTPError as e:
        # A failed external channel must never break the queue flow.
        log.warning("Telegram delivery failed for %s: %s", chat_id, e)


async def notify(db: Session, ticket: Ticket, kind: str) -> None:
    message = build_message(db, ticket, kind)
    note = Notification(ticket_id=ticket.id, kind=kind, message=message)
    db.add(note)
    db.commit()

    await manager.send(
        f"ticket:{ticket.id}",
        {"type": "notification", "data": {"kind": kind, "message": message,
                                          "created_at": note.created_at.isoformat()}},
    )

    if ticket.contact_channel == "telegram" and ticket.contact and TELEGRAM_BOT_TOKEN:
        await send_telegram(ticket.contact, message)
    elif ticket.contact_channel == "email" and ticket.contact:
        log.info("[email simulated] to=%s: %s", ticket.contact, message)

    log.info("Notification %s -> %s: %s", kind, ticket.code, message)


async def on_queue_changed(db: Session, ticket: Ticket | None = None, kind: str | None = None) -> None:
    """Run after every queue mutation: send the direct alert, proximity alerts, then push state."""
    if ticket and kind:
        await notify(db, ticket, kind)
    for upcoming in mark_upcoming(db):
        await notify(db, upcoming, "UPCOMING")
    await publish_changes()
