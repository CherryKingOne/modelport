"""Plugin base class: every capability is a plugin with ``apply(ctx, config)``."""

from __future__ import annotations

from typing import Any


class Plugin:
    """Base class for all ModelPort plugins.

    A plugin receives the kernel ``Context`` and a validated config dict, then
    registers services / routes / event handlers. It must not know about any
    other plugin's internals — only the service contracts it injects.
    """

    name: str = "plugin"

    def apply(self, ctx: "object", config: dict[str, Any]) -> None:  # pragma: no cover
        raise NotImplementedError