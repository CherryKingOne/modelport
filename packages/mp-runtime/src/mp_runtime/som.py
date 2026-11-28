"""SoM runtime worker stub. Implement ``invoke`` with a real SoM model."""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class SoMWorker(RuntimeWorker):
    modality = "som"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement SoM inference in SoMWorker.invoke")