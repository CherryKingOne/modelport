"""Minimal Prometheus-style metrics for ModelPort.

Metric names follow the ``mp:`` prefix convention (vLLM uses ``vllm:``).
Exposed at ``GET /metrics`` in Prometheus text exposition format.

Standard LLM inference metrics included:
- ``mp:request_total`` (counter)
- ``mp:request_errors_total`` (counter, by reason)
- ``mp:request_latency_seconds`` (histogram)
- ``mp:time_to_first_token_seconds`` (histogram)
- ``mp:inter_token_latency_seconds`` (histogram)
- ``mp:prompt_tokens_total`` / ``mp:generation_tokens_total`` (counter)
- ``mp:num_requests_running`` / ``mp:num_requests_waiting`` (gauge)
"""

from __future__ import annotations

import threading
from typing import Any

DEFAULT_BUCKETS = [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0]


def formatLabels(labels: dict[str, str]) -> str:
    if not labels:
        return ""
    inner = ",".join(f'{key}="{value}"' for key, value in labels.items())
    return "{" + inner + "}"


class Metrics:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.counters: dict[str, dict[str, Any]] = {}
        self.gauges: dict[str, dict[str, Any]] = {}
        self.histograms: dict[str, dict[str, Any]] = {}

    def inc(self, name: str, value: float = 1.0, **labels: str) -> None:
        with self.lock:
            key = name + formatLabels(labels)
            entry = self.counters.setdefault(key, {"name": name, "labels": labels, "value": 0.0})
            entry["value"] += value

    def set(self, name: str, value: float, **labels: str) -> None:
        with self.lock:
            key = name + formatLabels(labels)
            self.gauges[key] = {"name": name, "labels": labels, "value": value}

    def observe(self, name: str, value: float, **labels: str) -> None:
        with self.lock:
            key = name + formatLabels(labels)
            entry = self.histograms.setdefault(
                key,
                {"name": name, "labels": labels, "buckets": DEFAULT_BUCKETS, "counts": [0] * len(DEFAULT_BUCKETS), "sum": 0.0, "count": 0},
            )
            for index, bound in enumerate(entry["buckets"]):
                if value <= bound:
                    entry["counts"][index] += 1
            entry["sum"] += value
            entry["count"] += 1

    def render(self) -> str:
        lines: list[str] = []
        with self.lock:
            for entry in self.counters.values():
                lines.append(f"# TYPE {entry['name']} counter")
                lines.append(f"{entry['name']}{formatLabels(entry['labels'])} {entry['value']}")
            for entry in self.gauges.values():
                lines.append(f"# TYPE {entry['name']} gauge")
                lines.append(f"{entry['name']}{formatLabels(entry['labels'])} {entry['value']}")
            for entry in self.histograms.values():
                lines.append(f"# TYPE {entry['name']} histogram")
                for bound, count in zip(entry["buckets"], entry["counts"]):
                    lines.append(f'{entry["name"]}_bucket{formatLabels(entry["labels"])}le="{bound}",{count}')
                lines.append(f"{entry['name']}_sum{formatLabels(entry['labels'])} {entry['sum']}")
                lines.append(f"{entry['name']}_count{formatLabels(entry['labels'])} {entry['count']}")
        return "\n".join(lines) + "\n"


__all__ = ["Metrics", "DEFAULT_BUCKETS"]