"""Centralized exception handling and consistent API error responses.

All unhandled exceptions are converted into::

    { "error": { "code": "X", "message": "..." } }
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("rentmate.error")


def error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details is not None:
        payload["error"]["details"] = details
    return payload


def _sanitize_validation_errors(
    errors: list[dict[str, Any]] | Any,
) -> list[dict[str, Any]]:
    """Strip non-JSON-serializable values.

    Removes raw exception objects in ``ctx`` and decodes raw bytes in ``input``.
    Pydantic v2 places the raised exception in ``ctx`` for field validators;
    handlers must not leak those objects into the JSON response.
    """
    sanitized: list[dict[str, Any]] = []
    for err in errors:
        clean: dict[str, Any] = {}
        for k, v in err.items():
            if k == "ctx":
                continue
            if isinstance(v, bytes):
                clean[k] = v.decode("utf-8", errors="replace")
            elif isinstance(v, (int, float, bool, str)) or v is None:
                clean[k] = v
            elif isinstance(v, (list, tuple)):
                items: list[Any] = []
                for x in v:
                    if isinstance(x, bytes):
                        items.append(x.decode("utf-8", errors="replace"))
                    elif isinstance(x, (int, float, bool, str)) or x is None:
                        items.append(x)
                    else:
                        items.append(str(x))
                clean[k] = items
            else:
                clean[k] = str(v)
        ctx = err.get("ctx")
        if isinstance(ctx, dict):
            clean["ctx"] = {
                k: (v if isinstance(v, (int, float, bool, str)) or v is None else str(v))
                for k, v in ctx.items()
            }
        sanitized.append(clean)
    return sanitized


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers to the application."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Prefer a domain-provided error code when present (see app.services.errors).
        code = getattr(exc, "code", None)
        if not code:
            if exc.status_code == 401:
                code = "UNAUTHORIZED"
            elif exc.status_code == 403:
                code = "FORBIDDEN"
            elif exc.status_code == 404:
                code = "NOT_FOUND"
            elif exc.status_code == 409:
                code = "CONFLICT"
            elif exc.status_code == 422:
                code = "VALIDATION_ERROR"
            elif exc.status_code >= 500:
                code = "INTERNAL_ERROR"
            else:
                code = "HTTP_ERROR"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_payload(
                "VALIDATION_ERROR",
                "The request payload is invalid.",
                details=_sanitize_validation_errors(list(exc.errors())),
            ),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("IntegrityError on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=error_payload(
                "CONFLICT",
                "This operation conflicts with existing data (e.g. duplicate or "
                "still-in-use record).",
            ),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error(
            "Database error on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload(
                "DATABASE_ERROR",
                "A database error occurred. The request was not completed.",
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error(
            "Unhandled error on %s %s",
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload(
                "INTERNAL_ERROR",
                "Something went wrong. Your request was not completed. Please try again.",
            ),
        )
