"""Runtime worker base class.

A runtime worker wraps a concrete inference runtime (PyTorch model, ONNX
session, remote process, etc.). Providers in ``mp-provider-*`` adapt these
workers to the capability seams in ``mp-seams``.

Real models are loaded on the deployment server; this base only defines the
stable contract.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


def resolveModelPath(modelPath: str, modelsDir: str | None = None) -> Path:
    """Resolve a user-supplied model path.

    - ``~`` is expanded.
    - Relative paths are resolved against ``modelsDir`` or ``MP_MODELS_DIR``
      (default ``models``).
    """
    path = Path(modelPath).expanduser()
    if not path.is_absolute():
        base = Path(modelsDir or os.getenv("MP_MODELS_DIR", "models"))
        path = base / path
    return path.resolve()


class RuntimeWorker(ABC):
    modality: str = "unknown"

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.loaded = False

    @property
    def modelPath(self) -> Path | None:
        raw = self.config.get("model_path")
        return resolveModelPath(raw) if raw else None

    def load(self) -> None:
        self.loaded = True

    def unload(self) -> None:
        self.loaded = False

    def health(self) -> bool:
        return self.loaded

    @abstractmethod
    def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError