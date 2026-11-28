"""BerthManager: dock / depart model instances via registered provider factories."""

from __future__ import annotations

from typing import Any, Callable

from mp_kernel import Service
from mp_seams.model import ModelSpec

from mp_berth.registry import Berth, Registry

ProviderFactory = Callable[[Any, ModelSpec], Any]


class BerthManager(Service):
    name = "berth"

    def __init__(self, ctx: object) -> None:
        super().__init__(ctx)
        self.registry = Registry()
        self.berths: dict[str, Berth] = {}
        self._factories: dict[str, ProviderFactory] = {}

    # ---- provider registration ---------------------------------------
    def register_factory(self, name: str, factory: ProviderFactory) -> None:
        self._factories[name] = factory

    def available_providers(self) -> list[str]:
        return sorted(self._factories)

    # ---- lifecycle ----------------------------------------------------
    async def dock(self, spec: ModelSpec) -> Berth:
        if spec.id in self.berths:
            raise ValueError(f"berth already exists: {spec.id}")
        factory = self._factories.get(spec.provider)
        if factory is None:
            raise ValueError(
                f"unknown provider: {spec.provider} "
                f"(available: {', '.join(self.available_providers()) or 'none'})"
            )
        service = factory(self.ctx, spec)
        await service.load()
        berth = Berth(id=spec.id, spec=spec, service=service, status="docked")
        self.berths[spec.id] = berth
        self.registry.register(spec)
        self.ctx.emit("berth.docked", id=spec.id, modality=spec.modality)
        return berth

    async def depart(self, berth_id: str) -> None:
        berth = self.berths.pop(berth_id, None)
        if berth is None:
            raise ValueError(f"unknown berth: {berth_id}")
        await berth.service.unload()
        self.registry.remove(berth_id)
        self.ctx.emit("berth.departed", id=berth_id)

    # ---- lookup -------------------------------------------------------
    def get(self, berth_id: str) -> Berth | None:
        return self.berths.get(berth_id)

    def list(self) -> list[Berth]:
        return list(self.berths.values())

    def find_by_modality(self, modality: str) -> list[Berth]:
        return [b for b in self.berths.values() if b.spec.modality == modality]