"""Offline smoke test: assemble kernel + berth + echo provider without a server.

Run with: uv run python tests/smoke_offline.py
"""

import asyncio
import base64

from mp_berth import BerthPlugin
from mp_kernel import Context
from mp_tts_echo import TtsEchoProviderPlugin
from mp_seams.model import ModelSpec


async def main() -> None:
    ctx = Context()
    ctx.plugin(BerthPlugin())
    ctx.plugin(TtsEchoProviderPlugin())

    berth = ctx.get("berth")
    assert berth.available_providers() == ["echo-tts"]

    b = await berth.dock(ModelSpec(id="t1", modality="tts", provider="echo-tts"))
    assert b.status == "docked"
    assert b.service.health() is True

    result = await b.service.invoke({"text": "hi"})
    assert base64.b64decode(result["audio_b64"]) == b"hi"
    assert result["mime"] == "text/plain"

    await berth.depart("t1")
    assert berth.list() == []

    # isolate: child sees parent services, parent unaffected by child
    child = ctx.isolate()
    assert child.has("berth")

    await ctx.dispose()
    print("offline smoke OK")


if __name__ == "__main__":
    asyncio.run(main())