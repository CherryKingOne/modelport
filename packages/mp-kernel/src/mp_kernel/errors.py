"""Standardized error codes and the ModelPort error type.

Error locator format (定位码):

    {httpStatus}-{random6}-{REASON}

Example: ``404-A1B2C3-BERTH_NOT_FOUND``

- ``httpStatus``: 200 success / 4xx client / 5xx server
- ``random6``: 6-char uppercase hex, unique per occurrence (log locator)
- ``REASON``: stable UPPER_SNAKE_CASE machine-readable cause

The stable ``reason`` is the primary machine-readable identifier (Google
AIP-193 style); the full locator is for humans and log correlation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ErrorSpec:
    reason: str
    httpStatus: int
    title: str
    retryable: bool = False


ERROR_CATALOG: dict[str, ErrorSpec] = {
    # common
    "INVALID_REQUEST": ErrorSpec("INVALID_REQUEST", 400, "Invalid request"),
    "UNSUPPORTED_PARAMETER": ErrorSpec("UNSUPPORTED_PARAMETER", 400, "Unsupported parameter"),
    "UNAUTHORIZED": ErrorSpec("UNAUTHORIZED", 401, "Unauthorized"),
    "FORBIDDEN": ErrorSpec("FORBIDDEN", 403, "Forbidden"),
    "NOT_FOUND": ErrorSpec("NOT_FOUND", 404, "Not found"),
    "CONFLICT": ErrorSpec("CONFLICT", 409, "Conflict"),
    "VALIDATION_ERROR": ErrorSpec("VALIDATION_ERROR", 422, "Validation error"),
    "RATE_LIMITED": ErrorSpec("RATE_LIMITED", 429, "Rate limited", retryable=True),
    "INTERNAL_ERROR": ErrorSpec("INTERNAL_ERROR", 500, "Internal error"),
    "UPSTREAM_TIMEOUT": ErrorSpec("UPSTREAM_TIMEOUT", 504, "Upstream timeout", retryable=True),
    # berth
    "BERTH_NOT_FOUND": ErrorSpec("BERTH_NOT_FOUND", 404, "Berth not found"),
    "BERTH_EXISTS": ErrorSpec("BERTH_EXISTS", 409, "Berth already exists"),
    "PROVIDER_UNKNOWN": ErrorSpec("PROVIDER_UNKNOWN", 400, "Unknown provider"),
    "BERTH_LOAD_FAILED": ErrorSpec("BERTH_LOAD_FAILED", 503, "Berth load failed", retryable=True),
    # model
    "MODEL_NOT_FOUND": ErrorSpec("MODEL_NOT_FOUND", 404, "Model not found"),
    "NO_AVAILABLE_BERTH": ErrorSpec("NO_AVAILABLE_BERTH", 503, "No available berth", retryable=True),
    "MODEL_LOADING": ErrorSpec("MODEL_LOADING", 503, "Model loading", retryable=True),
    "INFERENCE_FAILED": ErrorSpec("INFERENCE_FAILED", 500, "Inference failed"),
    # protocol
    "PROTOCOL_UNSUPPORTED": ErrorSpec("PROTOCOL_UNSUPPORTED", 400, "Unsupported protocol"),
    "ENGINE_UNSUPPORTED": ErrorSpec("ENGINE_UNSUPPORTED", 400, "Unsupported inference engine"),
    "STREAM_FAILED": ErrorSpec("STREAM_FAILED", 500, "Stream failed"),
    # job
    "JOB_NOT_FOUND": ErrorSpec("JOB_NOT_FOUND", 404, "Job not found"),
    "JOB_FAILED": ErrorSpec("JOB_FAILED", 500, "Job failed"),
}


def makeLocator(httpStatus: int, reason: str, randomPart: str) -> str:
    return f"{httpStatus}-{randomPart}-{reason}"


class ModelPortError(Exception):
    """A domain error carrying a stable reason and an HTTP status."""

    def __init__(
        self,
        reason: str,
        detail: str | None = None,
        metadata: dict[str, Any] | None = None,
        httpStatus: int | None = None,
    ) -> None:
        spec = ERROR_CATALOG.get(reason)
        if spec is None:
            spec = ErrorSpec(reason, 500, "Internal error")
        self.spec = spec
        self.reason = reason
        self.httpStatus = httpStatus or spec.httpStatus
        self.detail = detail or spec.title
        self.metadata = metadata or {}
        super().__init__(self.detail)

    def toPayload(self, locator: str, requestId: str) -> dict[str, Any]:
        return {
            "error": {
                "code": locator,
                "httpStatus": self.httpStatus,
                "reason": self.reason,
                "domain": "modelport",
                "title": self.spec.title,
                "detail": self.detail,
                "instance": requestId,
                "retryable": self.spec.retryable,
                "metadata": self.metadata,
                "help": f"https://docs.modelport.io/errors/{self.reason}",
            }
        }


__all__ = ["ErrorSpec", "ERROR_CATALOG", "ModelPortError", "makeLocator"]