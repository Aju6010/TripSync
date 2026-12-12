"""HTTP limits and controls used by the TripSync API."""

from collections import OrderedDict
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def https_origin(value: str) -> bool:
    try:
        url = urlsplit(value)
        return bool(url.scheme == "https" and url.hostname and not url.username
                    and url.password is None and "*" not in value
                    and not url.path and not url.query and not url.fragment)
    except ValueError:
        return False


class RequestBodyLimit:
    """Enforce byte limits before the application consumes JSON or multipart."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            await self.app(scope, receive, send)
            return

        path = scope["path"].rstrip("/")
        limit = 11 * 1024 * 1024 if path == "/api/v1/documents" else 256 * 1024
        length = Headers(scope=scope).get("content-length")
        if length is not None:
            if not length.isascii() or not length.isdecimal() or len(length) > 12:
                await JSONResponse({"detail": "Invalid Content-Length."}, status_code=400)(scope, receive, send)
                return
            if int(length) > limit:
                await JSONResponse({"detail": "Request body is too large."}, status_code=413)(scope, receive, send)
                return

        received = 0

        async def receive_limited() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(413, "Request body is too large.")
            return message

        await self.app(scope, receive_limited, send)


class AuthThrottle:
    """Bound memory and synchronize the per-process auth rate limiter."""

    def __init__(self, window_seconds: int = 300, limit: int = 15, max_clients: int = 10_000) -> None:
        self.window = window_seconds
        self.limit = limit
        self.max_clients = max_clients
        self._attempts: OrderedDict[str, list[float]] = OrderedDict()
        self._lock = Lock()

    def clear(self) -> None:
        with self._lock:
            self._attempts.clear()

    def check(self, request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        with self._lock:
            now = monotonic()
            while self._attempts and next(iter(self._attempts.values()))[-1] <= now - self.window:
                self._attempts.popitem(last=False)
            recent = [attempt for attempt in self._attempts.get(ip, []) if attempt > now - self.window]
            if len(recent) >= self.limit or (not recent and ip not in self._attempts and len(self._attempts) >= self.max_clients):
                raise HTTPException(429, "Too many authentication requests. Try again later.",
                                    headers={"Retry-After": str(self.window)})
            recent.append(now)
            self._attempts[ip] = recent
            self._attempts.move_to_end(ip)
