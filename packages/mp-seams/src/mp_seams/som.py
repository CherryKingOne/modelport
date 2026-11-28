"""SoM (Set-of-Mark / segmentation-marking) capability seam.

Models in this category take an image and return marked regions / masks
(e.g. SAM, GroundingDINO, Set-of-Mark prompting).
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

from mp_seams.model import ModelService


@dataclass
class SoMRequest:
    image: bytes
    prompt: str | None = None
    max_marks: int = 16


@dataclass
class SoMResult:
    marks: list[dict[str, Any]] = field(default_factory=list)
    annotated_image: bytes | None = None


class SoMProvider(ModelService):
    modality = "som"

    async def mark(self, req: SoMRequest) -> SoMResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = SoMRequest(
            image=base64.b64decode(payload["image_b64"]),
            prompt=payload.get("prompt"),
            max_marks=int(payload.get("max_marks", 16)),
        )
        result = await self.mark(req)
        return {
            "marks": result.marks,
            "annotated_image_b64": (
                base64.b64encode(result.annotated_image).decode("ascii")
                if result.annotated_image
                else None
            ),
        }