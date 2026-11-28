"""Image generation capability seam."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

from mp_seams.model import ModelService


@dataclass
class ImageRequest:
    prompt: str
    width: int = 1024
    height: int = 1024
    steps: int = 20
    seed: int | None = None


@dataclass
class ImageResult:
    images: list[bytes]
    mime: str = "image/png"
    seeds: list[int] = field(default_factory=list)


class ImageProvider(ModelService):
    modality = "image"

    async def generate(self, req: ImageRequest) -> ImageResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = ImageRequest(
            prompt=payload.get("prompt", ""),
            width=int(payload.get("width", 1024)),
            height=int(payload.get("height", 1024)),
            steps=int(payload.get("steps", 20)),
            seed=payload.get("seed"),
        )
        result = await self.generate(req)
        return {
            "images_b64": [base64.b64encode(img).decode("ascii") for img in result.images],
            "mime": result.mime,
            "seeds": result.seeds,
        }