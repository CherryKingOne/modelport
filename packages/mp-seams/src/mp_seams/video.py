"""Video generation capability seam."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

from mp_seams.model import ModelService


@dataclass
class VideoRequest:
    prompt: str
    frames: int = 64
    fps: int = 8
    width: int = 512
    height: int = 512
    seed: int | None = None


@dataclass
class VideoResult:
    video: bytes
    mime: str = "video/mp4"


class VideoProvider(ModelService):
    modality = "video"

    async def generate(self, req: VideoRequest) -> VideoResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = VideoRequest(
            prompt=payload.get("prompt", ""),
            frames=int(payload.get("frames", 64)),
            fps=int(payload.get("fps", 8)),
            width=int(payload.get("width", 512)),
            height=int(payload.get("height", 512)),
            seed=payload.get("seed"),
        )
        result = await self.generate(req)
        return {
            "video_b64": base64.b64encode(result.video).decode("ascii"),
            "mime": result.mime,
        }