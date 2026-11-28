"""Context: the microkernel container.

Responsibilities (and nothing more):
- hold named services
- apply plugins
- dependency lookup with parent fallback (for ``isolate``)
- lifecycle effects (disposers)
- event emit/on
- scope isolation for multi-tenant berths
"""

from __future__ import annotations

import inspect
from typing import Any, Callable

from mp_kernel.events import EventBus
from mp_kernel.plugin import Plugin
from mp_kernel.service import Service


class Context:
    def __init__(self, parent: "Context | None" = None) -> None:
        self.parent = parent
        self._services: dict[str, Service] = {}
        self._plugins: list[Plugin] = []
        self._effects: list[Callable[[], Any]] = []
        self._children: list["Context"] = []
        self.events = EventBus()

    # ---- services -----------------------------------------------------
    def set(self, name: str, service: Service) -> Service:
        self._services[name] = service
        return service

    def get(self, name: str) -> Service:
        if name in self._services:
            return self._services[name]
        if self.parent is not None:
            return self.parent.get(name)
        raise KeyError(f"service not found: {name}")

    def has(self, name: str) -> bool:
        return name in self._services or (self.parent is not None and self.parent.has(name))

    # ---- plugins ------------------------------------------------------
    def plugin(self, plugin: Plugin, config: dict[str, Any] | None = None) -> Plugin:
        plugin.apply(self, config or {})
        self._plugins.append(plugin)
        return plugin

    # ---- lifecycle ----------------------------------------------------
    def effect(self, fn: Callable[[], Any]) -> Any:
        """Run ``fn`` now; if it returns a callable, register it as a disposer."""
        disposer = fn()
        if callable(disposer):
            self._effects.append(disposer)
        return disposer

    # ---- events -------------------------------------------------------
    def on(self, event: str, handler: Callable[..., Any]) -> Callable[..., Any]:
        return self.events.on(event, handler)

    def emit(self, event: str, **kwargs: Any) -> None:
        self.events.emit(event, **kwargs)

    # ---- isolation ----------------------------------------------------
    def isolate(self) -> "Context":
        child = Context(parent=self)
        self._children.append(child)
        return child

    # ---- teardown -----------------------------------------------------
    async def dispose(self) -> None:
        for disposer in reversed(self._effects):
            result = disposer()
            if inspect.isawaitable(result):
                await result
        self._effects.clear()
        for child in self._children:
            await child.dispose()
        self._children.clear()