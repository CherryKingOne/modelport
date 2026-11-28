"""HTTP middleware: request context, standardized errors, access logs."""

from __future__ import annotations

import secrets
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from mp_kernel.errors import ModelPortError, makeLocator
from mp_kernel.logging import getLogger, locatorVar, requestIdVar, traceIdVar
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = getLogger("route")

STATUS_REASON = {
    400: "INVALID_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    503: "NO_AVAILABLE_BERTH",
    504: "UPSTREAM_TIMEOUT",
}


def randomPart() -> str:
    return secrets.token_hex(3).upper()


def buildErrorResponse(
    request: Request,
    exc: ModelPortError,
    requestId: str,
    cause: BaseException | None = None,
) -> JSONResponse:
    locator = makeLocator(exc.httpStatus, exc.reason, randomPart())
    locatorVar.set(locator)
    metrics = getattr(request.app.state, "metrics", None)
    if metrics is not None:
        metrics.inc("mp:request_errors_total", 1, reason=exc.reason)
    logger.error(
        "http.error",
        extra={
            "event": "http.error",
            "error": {
                "reason": exc.reason,
                "code": locator,
                "retryable": exc.spec.retryable,
            },
            "http": {
                "method": request.method,
                "path": request.url.path,
                "status": exc.httpStatus,
            },
            "attrs": {"detail": exc.detail, "metadata": exc.metadata},
        },
        exc_info=cause,
    )
    return JSONResponse(
        status_code=exc.httpStatus,
        content=exc.toPayload(locator, requestId),
        headers={"X-Request-Id": requestId, "X-ModelPort-Locator": locator},
    )


async def modelPortErrorHandler(request: Request, exc: ModelPortError) -> JSONResponse:
    return buildErrorResponse(request, exc, requestIdVar.get())


async def httpExceptionHandler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    reason = STATUS_REASON.get(exc.status_code, "INTERNAL_ERROR")
    wrapped = ModelPortError(reason, detail=str(exc.detail), httpStatus=exc.status_code)
    return buildErrorResponse(request, wrapped, requestIdVar.get())


async def validationExceptionHandler(request: Request, exc: RequestValidationError) -> JSONResponse:
    wrapped = ModelPortError(
        "VALIDATION_ERROR",
        detail="request validation failed",
        metadata={"errors": exc.errors()},
    )
    return buildErrorResponse(request, wrapped, requestIdVar.get())


async def unhandledExceptionHandler(request: Request, exc: Exception) -> JSONResponse:
    wrapped = ModelPortError("INTERNAL_ERROR", detail="internal error")
    return buildErrorResponse(request, wrapped, requestIdVar.get(), cause=exc)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        requestId = request.headers.get("X-Request-Id") or "req_" + secrets.token_hex(4)
        requestIdVar.set(requestId)
        locatorVar.set("-")
        traceparent = request.headers.get("traceparent", "")
        parts = traceparent.split("-")
        traceId = parts[1] if len(parts) >= 3 and len(parts[1]) == 32 else secrets.token_hex(16)
        traceIdVar.set(traceId)
        start = time.perf_counter()
        response = await call_next(request)
        durationMs = round((time.perf_counter() - start) * 1000, 2)
        locator = response.headers.get("X-ModelPort-Locator")
        if not locator:
            locator = makeLocator(response.status_code, "OK", randomPart())
            response.headers["X-ModelPort-Locator"] = locator
        locatorVar.set(locator)
        response.headers["X-Request-Id"] = requestId
        response.headers["X-Trace-Id"] = traceId
        accessLog = getattr(request.app.state, "accessLog", "json")
        if accessLog == "json":
            logger.info(
                "http.access",
                extra={
                    "event": "http.access",
                    "http": {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": durationMs,
                    },
                },
            )
        return response


def installErrorHandlers(app: FastAPI) -> None:
    app.add_exception_handler(ModelPortError, modelPortErrorHandler)
    app.add_exception_handler(StarletteHTTPException, httpExceptionHandler)
    app.add_exception_handler(RequestValidationError, validationExceptionHandler)
    app.add_exception_handler(Exception, unhandledExceptionHandler)


__all__ = ["RequestContextMiddleware", "installErrorHandlers"]