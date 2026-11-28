"""Structured JSON logging for ModelPort.

Every log line is one JSON object with a stable schema. All logs within a
request carry the same ``request_id`` and ``locator`` so an error can be traced
from the HTTP response back to the exact log lines and source location.

Required fields: timestamp, level, service, event, message, request_id,
locator, trace_id, source.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from contextvars import ContextVar
from typing import Any

requestIdVar: ContextVar[str] = ContextVar("request_id", default="-")
locatorVar: ContextVar[str] = ContextVar("locator", default="-")
traceIdVar: ContextVar[str] = ContextVar("trace_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "service": "modelport",
            "event": getattr(record, "event", record.name),
            "message": record.getMessage(),
            "request_id": requestIdVar.get(),
            "locator": locatorVar.get(),
            "trace_id": traceIdVar.get(),
            "source": {
                "file": record.pathname,
                "line": record.lineno,
                "function": record.funcName,
            },
        }
        attrs = getattr(record, "attrs", None)
        if attrs:
            payload["attrs"] = attrs
        error = getattr(record, "error", None)
        if error:
            payload["error"] = error
        http = getattr(record, "http", None)
        if http:
            payload["http"] = http
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setupLogger(level: str = "INFO") -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger("modelport")
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
    root.propagate = False
    return root


def getLogger(name: str) -> logging.Logger:
    return logging.getLogger(f"modelport.{name}")


__all__ = ["JsonFormatter", "setupLogger", "getLogger", "requestIdVar", "locatorVar", "traceIdVar"]