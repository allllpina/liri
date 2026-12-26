"""Maps domain exceptions to HTTP responses, so routers do not have to."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import QueueUnavailableError, StorageUnavailableError
from app.services.exceptions import (
    BusinessLogicError,
    InputTooLargeError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitedError,
)

_STATUS_BY_EXCEPTION = {
    NotFoundError: 404,
    PermissionDeniedError: 403,
    BusinessLogicError: 400,
    QueueUnavailableError: 503,
    InputTooLargeError: 413,
    RateLimitedError: 429,
    StorageUnavailableError: 503,
}


def _handler(status_code: int):
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    return handler


def register_exception_handlers(app: FastAPI) -> None:
    for exception_type, status_code in _STATUS_BY_EXCEPTION.items():
        app.add_exception_handler(exception_type, _handler(status_code))
