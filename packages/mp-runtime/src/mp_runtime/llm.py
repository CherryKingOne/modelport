"""LLM runtime worker stub. Implement ``invoke`` with a real LLM runtime."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class LLMWorker(RuntimeWorker):
    modality = "llm"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement LLM inference in LLMWorker.invoke")