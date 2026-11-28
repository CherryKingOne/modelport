"""ModelPort route plugin: builds the unified outbound API gateway."""

from mp_kernel import Plugin
from mp_route.gateway import create_app


class RoutePlugin(Plugin):
    """Registers the FastAPI gateway as the ``route`` service."""

    name = "mp-route"

    def apply(self, ctx, config):
        ctx.set("route", create_app(ctx))


__all__ = ["create_app", "RoutePlugin"]