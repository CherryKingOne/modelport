"""ASR runtime worker stub. Implement ``invoke`` with a real ASR model."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class ASRWorker(RuntimeWorker):
    modality = "asr"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement ASR inference in ASRWorker.invoke")