import json
import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logging_config import request_id_var
from app.security import AUTH_COOKIE

logger = logging.getLogger("app.request")

REQUEST_ID_HEADER = "X-Request-ID"
# Only trust client-supplied IDs that are short and log-safe.
_VALID_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestContextMiddleware:
    """Assigns a request ID, echoes it in the response, and logs one line per request.

    Unhandled exceptions are logged with a traceback and returned as a 500 that
    includes the request ID, so a user's error report can be matched to the logs.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get(REQUEST_ID_HEADER, "")
        request_id = incoming if _VALID_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            logger.exception("Unhandled exception")
            if response_started:
                raise
            body = json.dumps({"detail": "Internal server error", "request_id": request_id})
            await send_wrapper(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send_wrapper({"type": "http.response.body", "body": body.encode()})
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            level = logging.ERROR if status_code >= 500 else logging.INFO
            logger.log(
                level,
                "%s %s -> %s",
                scope["method"],
                scope["path"],
                status_code,
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "client": scope["client"][0] if scope.get("client") else None,
                },
            )
            request_id_var.reset(token)


CSRF_HEADER = "X-Requested-With"
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class CsrfHeaderMiddleware:
    """Rejects cookie-authenticated, state-changing API requests that lack the CSRF header.

    Requests without the auth cookie (register, login, Swagger's first call) have no session to forge.
    shortcut: login CSRF is not blocked; add an Origin check if that ever matters.

    A browser only lets a cross-site page add a custom header after a CORS preflight, which
    `cors_origins` denies. The auth cookie is also SameSite=Lax.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in _SAFE_METHODS
            and scope["path"].startswith("/api/")
            and CSRF_HEADER not in (headers := Headers(scope=scope))
            and f"{AUTH_COOKIE}=" in headers.get("cookie", "")
        ):
            await JSONResponse({"detail": f"Missing {CSRF_HEADER} header"}, 403)(
                scope, receive, send
            )
            return
        await self.app(scope, receive, send)
