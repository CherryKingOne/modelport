"""Echo provider: a fake TTS backend used to validate the shortest path.

It does not synthesize audio; it echoes the input text back as bytes so the
whole dock -> route -> invoke pipeline can be exercised without a GPU.
"""

from __future__ import annotations

from mp_kernel import Plugin
from mp_seams.model import ModelSpec
from mp_seams.tts import TTSProvider, TTSRequest, TTSResult


class EchoTTS(TTSProvider):
    async def synthesize(self, req: TTSRequest) -> TTSResult:
        return TTSResult(audio=(req.text or "").encode("utf-8"), mime="text/plain")


class TtsEchoProviderPlugin(Plugin):
    name = "mp-tts-echo"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("echo-tts", lambda context, spec: EchoTTS(context, spec))


__all__ = ["EchoTTS", "TtsEchoProviderPlugin"]