"""TTS runtime worker stub. Implement ``invoke`` with a real TTS model."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class TTSWorker(RuntimeWorker):
    modality = "tts"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement TTS inference in TTSWorker.invoke")