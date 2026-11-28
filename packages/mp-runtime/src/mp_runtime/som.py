"""SoM (decision model) runtime worker stub.

Implement ``invoke`` with a real decision model. Input/output follow the
``SomRequest`` / ``SomResult`` contract in ``mp-seams``.
"""

from __future__ import annotations

from typing import Any

from mp_runtime.base import RuntimeWorker


class SomWorker(RuntimeWorker):
    modality = "som"

    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("implement decision inference in SomWorker.invoke")