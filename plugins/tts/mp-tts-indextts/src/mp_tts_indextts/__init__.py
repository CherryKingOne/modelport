"""IndexTTS provider plugin for ModelPort.

One plugin covers the whole IndexTTS family (1.0 / 1.5 / 2 / 2.5). The concrete
release is chosen per berth via ``config.version`` (``auto`` by default, which
sniffs the checkpoint directory layout).

Usage::

    mp dock --id tts-1 --modality tts --provider indextts \\
      --model-path /data/models/IndexTTS-2.5
    mp tts --model tts-1 --text "你好世界" --voice ref.wav --out hello.wav
"""

from mp_tts_indextts.adapters import (
    ADAPTERS,
    IndexTTSAdapter,
    IndexTTSV1Adapter,
    IndexTTSV2Adapter,
    IndexTTSV25Adapter,
    detectVersion,
    getAdapter,
)
from mp_tts_indextts.provider import IndexTTSProvider, IndexTTSProviderPlugin, ensureRepoOnPath

__all__ = [
    "IndexTTSProvider",
    "IndexTTSProviderPlugin",
    "ensureRepoOnPath",
    "IndexTTSAdapter",
    "IndexTTSV1Adapter",
    "IndexTTSV2Adapter",
    "IndexTTSV25Adapter",
    "ADAPTERS",
    "detectVersion",
    "getAdapter",
]