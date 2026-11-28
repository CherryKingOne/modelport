"""Acceptance test for the observability protocol.

Run: uv run python tests/test_observability.py
"""

import json
import logging

from mp_kernel.errors import ModelPortError, makeLocator
from mp_kernel.logging import JsonFormatter, locatorVar, requestIdVar, traceIdVar
from mp_route.metrics import Metrics


def testLocator() -> None:
    locator = makeLocator(404, "BERTH_NOT_FOUND", "ABC123")
    assert locator == "404-ABC123-BERTH_NOT_FOUND"
    assert locator.startswith("404-")
    assert locator.endswith("-BERTH_NOT_FOUND")


def testErrorPayload() -> None:
    error = ModelPortError(
        "BERTH_NOT_FOUND",
        detail="berth 'x' does not exist",
        metadata={"berthId": "x"},
    )
    payload = error.toPayload("404-ABC123-BERTH_NOT_FOUND", "req_1")["error"]
    for key in [
        "code",
        "httpStatus",
        "reason",
        "domain",
        "title",
        "detail",
        "instance",
        "retryable",
        "metadata",
        "help",
    ]:
        assert key in payload, key
    assert payload["reason"] == "BERTH_NOT_FOUND"
    assert payload["httpStatus"] == 404
    assert payload["code"] == "404-ABC123-BERTH_NOT_FOUND"
    assert payload["instance"] == "req_1"


def testJsonLog() -> None:
    requestIdVar.set("req_1")
    locatorVar.set("200-ABC123-OK")
    traceIdVar.set("a" * 32)
    record = logging.LogRecord(
        "modelport", logging.INFO, __file__, 10, "hello", None, None
    )
    record.event = "http.access"
    output = json.loads(JsonFormatter().format(record))
    for key in [
        "timestamp",
        "level",
        "service",
        "event",
        "message",
        "request_id",
        "locator",
        "trace_id",
        "source",
    ]:
        assert key in output, key
    assert output["request_id"] == "req_1"
    assert output["trace_id"] == "a" * 32
    assert output["locator"] == "200-ABC123-OK"


def testMetrics() -> None:
    metrics = Metrics()
    metrics.inc("mp:request_total", 1, modality="tts")
    metrics.observe("mp:request_latency_seconds", 0.02, modality="tts")
    text = metrics.render()
    assert 'mp:request_total{modality="tts"} 1.0' in text
    assert "# TYPE mp:request_latency_seconds histogram" in text
    assert "mp:request_latency_seconds_count{modality=\"tts\"} 1" in text


def main() -> None:
    testLocator()
    testErrorPayload()
    testJsonLog()
    testMetrics()
    print("observability protocol OK")


if __name__ == "__main__":
    main()