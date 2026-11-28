"""Service base class: a capability registered into the Context."""

from __future__ import annotations


class Service:
    """Base class for anything registered as a named service on the Context."""

    name: str = "service"

    def __init__(self, ctx: "object") -> None:
        self.ctx = ctx