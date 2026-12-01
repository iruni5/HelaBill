"""One place that maps domain errors to the standard error body (§4, §9)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from tariff_engine import NoTariffForDate, TariffEngineError

from .logging import request_id_var

log = logging.getLogger("helabill.errors")


class ApiError(Exception):
    """An error whose ``message`` is safe to show to users."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
        self.headers = headers


def not_found(entity: str = "Resource") -> ApiError:
    return ApiError(404, "NOT_FOUND", f"{entity} not found")


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id_var.get(),
        }
    }


def _json(
    status: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(error_body(code, message, details), status_code=status, headers=headers)


_HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    413: "FILE_TOO_LARGE",
    429: "RATE_LIMITED",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _json(exc.status_code, exc.code, exc.message, exc.details, exc.headers)

    @app.exception_handler(TariffEngineError)
    async def _engine_error(_: Request, exc: TariffEngineError) -> JSONResponse:
        details = {k: str(v) if not isinstance(v, list) else v for k, v in exc.details.items()}
        message = exc.message
        if isinstance(exc, NoTariffForDate):
            message = "No tariff is available for these dates."
        return _json(422, exc.code, message, details)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {"loc": [str(p) for p in err.get("loc", [])], "message": err.get("msg", "")}
            for err in exc.errors()
        ]
        return _json(422, "VALIDATION_ERROR", "Some fields are invalid.", {"fields": fields})

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return _json(exc.status_code, code, message)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        # Stack traces stay in the server log; never in the response (§9).
        log.exception("unhandled error: %s", type(exc).__name__)
        return _json(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
