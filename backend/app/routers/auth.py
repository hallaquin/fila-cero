from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from ..auth import (
    ACCESS_KEY,
    MANAGER_KEY,
    bearer_token,
    check_password,
    create_session,
    current_session,
    end_session,
    set_access_password,
)
from ..database import get_db
from ..models import Counter, OperatorSession
from ..rate_limit import check_login_allowed, failed_login_limiter
from ..schemas import CounterOut

router = APIRouter(prefix="/api/auth", tags=["Acceso"])


class LoginIn(BaseModel):
    counter_id: int
    password: str = Field(max_length=128)


class SessionOut(BaseModel):
    token: str | None = None
    counter: CounterOut
    expires_at: datetime


class AccessPasswordIn(BaseModel):
    manager_password: str = Field(max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def differs_from_manager(self):
        if len(self.new_password.strip()) < 8:
            raise ValueError("La clave debe tener al menos 8 letras o números")
        if self.new_password == self.manager_password:
            raise ValueError("La clave de acceso debe ser distinta a la del encargado")
        return self


# Sync handlers: scrypt is CPU-bound, so FastAPI runs them in a worker thread.

@router.post("/login", response_model=SessionOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    """Operator login: access password + the counter they will work at."""
    limit_key = check_login_allowed(request, "login")
    if not check_password(db, ACCESS_KEY, data.password):
        failed_login_limiter.add(limit_key)
        raise HTTPException(401, "Clave de acceso incorrecta")
    counter = db.get(Counter, data.counter_id)
    if not counter or not counter.active:
        raise HTTPException(404, "Taquilla no disponible")
    failed_login_limiter.reset(limit_key)
    token, session = create_session(db, counter.id)
    return SessionOut(token=token, counter=CounterOut.model_validate(counter), expires_at=session.expires_at)


@router.get("/me", response_model=SessionOut)
def me(session: OperatorSession = Depends(current_session)):
    return SessionOut(counter=CounterOut.model_validate(session.counter), expires_at=session.expires_at)


@router.post("/logout", status_code=204)
def logout(token: str = Depends(bearer_token), db: Session = Depends(get_db)):
    end_session(db, token)
    return Response(status_code=204)


@router.post("/access-password", status_code=204)
def change_access_password(data: AccessPasswordIn, request: Request, db: Session = Depends(get_db)):
    """Manager only: sets a new operator access password and closes all operator sessions."""
    limit_key = check_login_allowed(request, "manager")
    if not check_password(db, MANAGER_KEY, data.manager_password):
        failed_login_limiter.add(limit_key)
        raise HTTPException(401, "Clave del encargado incorrecta")
    failed_login_limiter.reset(limit_key)
    set_access_password(db, data.new_password)
    return Response(status_code=204)
