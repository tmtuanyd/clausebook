"""Request ids, access logs, security headers and a body size limit.

Written as one plain ASGI middleware. Starlette's BaseHTTPMiddleware is
simpler to write, but it puts a buffer between the route and the socket, which
would delay the answer stream and hide the visitor's disconnect.
"""

import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from clausebook.http.errors import error_response

log = structlog.get_logger()

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
}


class _BodyTooLargeError(Exception):
    pass


class RequestMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self._app = app
        self._max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex[:12]
        scope.setdefault("state", {})["request_id"] = request_id
        started = time.perf_counter()
        status = 0
        received = 0

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-Id"] = request_id
                for name, value in _SECURITY_HEADERS.items():
                    headers.setdefault(name, value)
                if headers.get("content-type", "").startswith("text/event-stream"):
                    # A proxy that compresses the stream would hold it back until the end.
                    headers["Cache-Control"] = "no-cache, no-transform"
            await send(message)

        async def receive_limited() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self._max_body_bytes:
                raise _BodyTooLargeError
            return message

        with structlog.contextvars.bound_contextvars(request_id=request_id):
            try:
                declared = Headers(scope=scope).get("content-length", "0")
                if declared.isdigit() and int(declared) > self._max_body_bytes:
                    raise _BodyTooLargeError
                await self._app(scope, receive_limited, send_with_headers)
            except _BodyTooLargeError:
                response = error_response(
                    "file_too_large", "This request is too large.", 413, request_id
                )
                await response(scope, receive, send_with_headers)
            finally:
                log.info(
                    "request",
                    method=scope["method"],
                    path=scope["path"],
                    status=status or "cancelled",
                    ms=round((time.perf_counter() - started) * 1000),
                )
