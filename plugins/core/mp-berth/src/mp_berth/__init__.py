"""ModelPort berth management."""

from mp_kernel import Plugin

from mp_berth.manager import BerthManager
from mp_berth.registry import Berth, Registry

__all__ = ["BerthManager", "Berth", "Registry", "BerthPlugin"]


class BerthPlugin(Plugin):
    """Registers the ``berth`` service into the kernel context."""

    name = "mp-berth"

    def apply(self, ctx, config):
        ctx.set("berth", BerthManager(ctx))