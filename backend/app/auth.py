from datetime import timedelta

from fastapi import Depends, Header, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import MANAGER_PASSWORD, OPERATOR_ACCESS_PASSWORD, SESSION_HOURS
from .database import get_db
from .models import OperatorSession, Setting, now
from .security import hash_password, new_token, token_hash, verify_password

ACCESS_KEY = "operator_access_password"
MANAGER_KEY = "manager_password"


def ensure_passwords(db: Session) -> None:
    """Store the initial passwords (hashed) on first start."""
    for key, value in ((ACCESS_KEY, OPERATOR_ACCESS_PASSWORD), (MANAGER_KEY, MANAGER_PASSWORD)):
        if not db.get(Setting, key):
            db.add(Setting(key=key, value=hash_password(value)))
    db.commit()


def check_password(db: Session, key: str, password: str) -> bool:
    setting = db.get(Setting, key)
    return bool(setting) and verify_password(password, setting.value)


def set_access_password(db: Session, new_password: str) -> None:
    db.get(Setting, ACCESS_KEY).value = hash_password(new_password)
    # Changing the access password logs every operator out.
    db.execute(delete(OperatorSession))
    db.commit()


def create_session(db: Session, counter_id: int) -> tuple[str, OperatorSession]:
    db.execute(delete(OperatorSession).where(OperatorSession.expires_at < now()))
    token = new_token()
    session = OperatorSession(
        token_hash=token_hash(token),
        counter_id=counter_id,
        expires_at=now() + timedelta(hours=SESSION_HOURS),
    )
    db.add(session)
    db.commit()
    return token, session


def end_session(db: Session, token: str) -> None:
    db.execute(delete(OperatorSession).where(OperatorSession.token_hash == token_hash(token)))
    db.commit()


def bearer_token(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Inicie sesión para continuar")
    return authorization[7:].strip()


def current_session(
    token: str = Depends(bearer_token), db: Session = Depends(get_db)
) -> OperatorSession:
    session = db.scalar(select(OperatorSession).where(OperatorSession.token_hash == token_hash(token)))
    if not session or session.expires_at < now():
        raise HTTPException(401, "Sesión vencida o inválida. Inicie sesión de nuevo")
    return session
