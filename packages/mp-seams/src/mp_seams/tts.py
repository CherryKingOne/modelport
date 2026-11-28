"""TTS (text-to-speech) capability seam."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

from mp_seams.model import ModelService


@dataclass
class TTSRequest:
    text: str
    voice: str | None = None
    speed: float = 1.0


@dataclass
class TTSResult:
    audio: bytes
    mime: str = "audio/wav"


class TTSProvider(ModelService):
    modality = "tts"

    async def synthesize(self, req: TTSRequest) -> TTSResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = TTSRequest(
            text=payload.get("text", ""),
            voice=payload.get("voice"),
            speed=float(payload.get("speed", 1.0)),
        )
        result = await self.synthesize(req)
        return {
            "audio_b64": base64.b64encode(result.audio).decode("ascii"),
            "mime": result.mime,
        }