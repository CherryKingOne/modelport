"""Image runtime worker stub. Implement ``invoke`` with a real image model."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class ImageWorker(RuntimeWorker):
    modality = "image"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement image inference in ImageWorker.invoke")