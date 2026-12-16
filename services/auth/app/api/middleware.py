import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.core.logging import request_id_var

logger = logging.getLogger("app.request")
QUIET_PATHS = {
    "/health",
    "/ready",
}  # probes run every few seconds: keep them out of INFO


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Gives every request an id (from the gateway, or a fresh one) and logs one line for it."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500  # what the log says if the app crashes before answering
        path = request.scope["path"]  # never the query string: it may carry a token
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            logger.log(
                logging.DEBUG if path in QUIET_PATHS else logging.INFO,
                "request",
                extra={
                    "fields": {
                        "method": request.method,
                        "path": path,
                        "status": status,
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    }
                },
            )
            request_id_var.reset(token)
