"""Runtime worker base class.

A runtime worker wraps a concrete inference runtime (PyTorch model, ONNX
session, remote process, etc.). Providers in ``mp-provider-*`` adapt these
workers to the capability seams in ``mp-seams``.

Real models are loaded on the deployment server; this base only defines the
stable contract.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class RuntimeWorker(ABC):
    modality: str = "unknown"

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.loaded = False

    def load(self) -> None:
        self.loaded = True

    def unload(self) -> None:
        self.loaded = False

    def health(self) -> bool:
        return self.loaded

    @abstractmethod
    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError