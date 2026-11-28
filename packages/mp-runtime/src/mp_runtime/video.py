"""Video runtime worker stub. Implement ``invoke`` with a real video model."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class VideoWorker(RuntimeWorker):
    modality = "video"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement video inference in VideoWorker.invoke")