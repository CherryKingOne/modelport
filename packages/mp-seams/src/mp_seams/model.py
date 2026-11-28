"""Base model contract shared by every modality seam."""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from typing import Any

from mp_kernel import Service


@dataclass
class ModelSpec:
    """Declarative description of a berth (a deployed model instance)."""

    id: str
    modality: str
    provider: str
    version: str = "latest"
    config: dict[str, Any] = field(default_factory=dict)


class ModelService(Service, ABC):
    """Base class for all model providers.

    A provider is the *implementation* side of a capability seam. It knows how
    to load/unload a concrete runtime and how to answer a normalized payload.
    """

    modality: str = "unknown"

    def __init__(self, ctx: object, spec: ModelSpec) -> None:
        super().__init__(ctx)
        self.spec = spec
        self._loaded = False

    @property
    def loaded(self) -> bool:
        return self._loaded

    async def load(self) -> None:
        self._loaded = True

    async def unload(self) -> None:
        self._loaded = False

    def health(self) -> bool:
        return self._loaded

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        raise NotImplementedError(f"{type(self).__name__} does not implement invoke()")