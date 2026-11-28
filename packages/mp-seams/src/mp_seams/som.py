"""SoM (decision model) capability seam.

SoM is a **decision model**: it maps a state/context (and optional candidate
actions) to a decision, a confidence score and an explanation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mp_seams.model import ModelService


@dataclass
class SomRequest:
    """Input for a decision model."""

    state: dict[str, Any]
    context: dict[str, Any] = field(default_factory=dict)
    options: list[dict[str, Any]] = field(default_factory=list)
    constraints: dict[str, Any] = field(default_factory=dict)


@dataclass
class SomResult:
    """Decision output."""

    decision: Any
    score: float | None = None
    explanation: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class SomProvider(ModelService):
    modality = "som"

    async def decide(self, req: SomRequest) -> SomResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = SomRequest(
            state=payload.get("state", {}),
            context=payload.get("context") or {},
            options=payload.get("options") or [],
            constraints=payload.get("constraints") or {},
        )
        result = await self.decide(req)
        return {
            "decision": result.decision,
            "score": result.score,
            "explanation": result.explanation,
            "metadata": result.metadata,
        }