"""Berth registry: the model catalog of specs available to dock."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mp_seams.model import ModelSpec


@dataclass
class Berth:
    id: str
    spec: ModelSpec
    service: Any
    status: str = "docked"


class Registry:
    def __init__(self) -> None:
        self._specs: dict[str, ModelSpec] = {}

    def register(self, spec: ModelSpec) -> None:
        self._specs[spec.id] = spec

    def get(self, berth_id: str) -> ModelSpec | None:
        return self._specs.get(berth_id)

    def list(self) -> list[ModelSpec]:
        return list(self._specs.values())

    def remove(self, berth_id: str) -> None:
        self._specs.pop(berth_id, None)