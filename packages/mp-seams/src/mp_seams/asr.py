"""ASR (automatic speech recognition) capability seam."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

from mp_seams.model import ModelService


@dataclass
class ASRRequest:
    audio: bytes
    language: str | None = None
    sample_rate: int = 16000


@dataclass
class ASRResult:
    text: str
    segments: list[dict[str, Any]] = field(default_factory=list)


class ASRProvider(ModelService):
    modality = "asr"

    async def transcribe(self, req: ASRRequest) -> ASRResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = ASRRequest(
            audio=base64.b64decode(payload["audio_b64"]),
            language=payload.get("language"),
            sample_rate=int(payload.get("sample_rate", 16000)),
        )
        result = await self.transcribe(req)
        return {"text": result.text, "segments": result.segments}