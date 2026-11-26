import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import CORS_ORIGINS
from .queue_service import QueueError
from .rate_limit import ApiRateLimitMiddleware
from .routers import auth, counters, public, tickets
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    yield


app = FastAPI(
    title="Fila Cero API",
    description="Sistema digital de gestión de turnos para atención ciudadana.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(ApiRateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(QueueError)
async def queue_error_handler(request: Request, exc: QueueError):
    body = {"detail": exc.message}
    if exc.ticket_id:
        body["ticket_id"] = exc.ticket_id
    return JSONResponse(status_code=exc.status_code, content=body)


@app.get("/api/health", tags=["Público"])
def health():
    return {"status": "ok"}


app.include_router(public.router)
app.include_router(tickets.router)
app.include_router(counters.router)
app.include_router(counters.operator)
app.include_router(auth.router)
app.include_router(public.ws_router)
app.include_router(tickets.ws_router)
