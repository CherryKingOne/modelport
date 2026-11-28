"""Structured logging for ModelPort.

Supports two formats aligned with LLM inference serving practice:

- ``json`` (default): one JSON object per line, with stable schema and
  ``gen_ai.*`` fields for model inference (OpenTelemetry GenAI style).
- ``text``: vLLM-like human-readable line
  ``LEVEL MM-DD HH:MM:SS [file:line] message [request_id=... locator=...]``.

All logs within a request carry the same ``request_id`` and ``locator``.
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
        genAi = getattr(record, "genAi", None)
        if genAi:
            payload["gen_ai"] = genAi
        error = getattr(record, "error", None)
        if error:
            payload["error"] = error
        http = getattr(record, "http", None)
        if http:
            payload["http"] = http
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__(
            fmt="%(levelname)s %(asctime)s [%(filename)s:%(lineno)d] %(message)s",
            datefmt="%m-%d %H:%M:%S",
        )

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        return f"{base} [request_id={requestIdVar.get()} locator={locatorVar.get()}]"


def setupLogger(level: str = "INFO", logFormat: str = "json", logFile: str = "") -> logging.Logger:
    formatter = JsonFormatter() if logFormat == "json" else TextFormatter()
    root = logging.getLogger("modelport")
    root.handlers.clear()
    streamHandler = logging.StreamHandler(sys.stdout)
    streamHandler.setFormatter(formatter)
    root.addHandler(streamHandler)
    if logFile:
        fileHandler = logging.FileHandler(logFile, encoding="utf-8")
        fileHandler.setFormatter(formatter)
        root.addHandler(fileHandler)
    root.setLevel(level.upper())
    root.propagate = False
    return root


def getLogger(name: str) -> logging.Logger:
    return logging.getLogger(f"modelport.{name}")


__all__ = [
    "JsonFormatter",
    "TextFormatter",
    "setupLogger",
    "getLogger",
    "requestIdVar",
    "locatorVar",
    "traceIdVar",
]