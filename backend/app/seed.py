"""Seed data: 3 services and 2 counters. Runs on startup if the database is empty."""
from sqlalchemy import select

from .auth import ensure_passwords
from .database import Base, SessionLocal, engine
from .models import Counter, Service


def seed() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_passwords(db)
        if db.scalar(select(Service).limit(1)):
            return

        info = Service(id=1, name="Información General", prefix="A", avg_minutes=3,
                       description="Consultas y orientación sobre trámites")
        docs = Service(id=2, name="Recepción de Documentos", prefix="B", avg_minutes=6,
                       description="Entrega de recaudos para trámites")
        certs = Service(id=3, name="Entrega de Certificados", prefix="C", avg_minutes=4,
                        description="Retiro de certificados y constancias")

        db.add_all([
            info, docs, certs,
            Counter(id=1, name="Taquilla 1", services=[info, certs]),
            Counter(id=2, name="Taquilla 2", services=[docs, info]),
        ])
        db.commit()
        print("Seed: 3 services and 2 counters created.")


if __name__ == "__main__":
    seed()
