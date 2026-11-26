"""In-memory rate limiting per client IP (single backend process)."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .config import (
    LOGIN_LOCKOUT_MINUTES,
    MAX_FAILED_LOGINS,
    RATE_LIMIT_PER_MINUTE,
    TICKETS_PER_10_MINUTES,
)


class SlidingWindow:
    def __init__(self, limit: int, seconds: float):
        self.limit = limit
        self.seconds = seconds
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        q = self.hits[key]
        while q and q[0] <= now - self.seconds:
            q.popleft()
        if not q:
            del self.hits[key]  # keep memory bounded for one-off clients
            return deque()
        return q

    def retry_after(self, key: str) -> int:
        """Seconds until `key` may act again; 0 if it is under the limit."""
        now = time.monotonic()
        q = self._prune(key, now)
        if len(q) < self.limit:
            return 0
        return max(1, int(q[0] + self.seconds - now) + 1)

    def add(self, key: str) -> None:
        self.hits[key].append(time.monotonic())

    def hit(self, key: str) -> int:
        """Count one action; returns retry-after seconds if it exceeds the limit (not counted)."""
        wait = self.retry_after(key)
        if not wait:
            self.add(key)
        return wait

    def reset(self, key: str) -> None:
        self.hits.pop(key, None)


api_limiter = SlidingWindow(RATE_LIMIT_PER_MINUTE, 60)
ticket_limiter = SlidingWindow(TICKETS_PER_10_MINUTES, 600)
# Only failed attempts are counted; reaching the limit locks the IP out for the window.
failed_login_limiter = SlidingWindow(MAX_FAILED_LOGINS, LOGIN_LOCKOUT_MINUTES * 60)


def client_ip(request: Request) -> str:
    # Behind nginx, uvicorn --proxy-headers sets request.client from X-Forwarded-For.
    return request.client.host if request.client else "unknown"


def too_many(wait: int, message: str) -> HTTPException:
    return HTTPException(429, message, headers={"Retry-After": str(wait)})


def check_ticket_limit(request: Request) -> None:
    wait = ticket_limiter.hit(client_ip(request))
    if wait:
        raise too_many(wait, "Demasiadas solicitudes de turno desde este dispositivo. Intenta más tarde.")


def check_login_allowed(request: Request, scope: str) -> str:
    key = f"{scope}:{client_ip(request)}"
    wait = failed_login_limiter.retry_after(key)
    if wait:
        minutes = (wait + 59) // 60
        raise too_many(wait, f"Demasiados intentos fallidos. Intenta de nuevo en {minutes} min.")
    return key


def check_pin_allowed(request: Request, document_id: str) -> list[str]:
    """PINs are short, so failures lock both the client IP and the document."""
    keys = [f"pin-ip:{client_ip(request)}", f"pin-doc:{document_id}"]
    wait = max(failed_login_limiter.retry_after(k) for k in keys)
    if wait:
        raise too_many(wait, f"Demasiados intentos de PIN. Intenta de nuevo en {(wait + 59) // 60} min.")
    return keys


class ApiRateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/api/"):
            wait = api_limiter.hit(client_ip(request))
            if wait:
                return JSONResponse(
                    {"detail": "Demasiadas peticiones. Espera un momento."},
                    status_code=429,
                    headers={"Retry-After": str(wait)},
                )
        return await call_next(request)
