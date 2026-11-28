"""IndexTTS provider: one adapter for the whole IndexTTS family.

The provider is version agnostic. It resolves the model directory, picks an
adapter (``auto`` sniffs the layout, or pin ``version`` in the config), builds
the upstream model once on ``load()`` and reuses it for every ``invoke()``.

The upstream ``indextts`` package is not on PyPI. Either install the official
repo into the environment, or point ``config.repo_path`` at a local clone and
the provider prepends it to ``sys.path`` on load.

Docking::

    mp dock --id tts-1 --modality tts --provider indextts \
      --model-path /data/models/IndexTTS-2.5 \
      --config '{"repo_path":"/data/index-tts"}'

Calling::

    mp tts --model tts-1 --text "你好世界" --voice ref.wav --out hello.wav
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from mp_kernel import Plugin
from mp_kernel.errors import ModelPortError
from mp_kernel.logging import getLogger
from mp_runtime.base import resolveModelPath
from mp_seams.tts import TTSProvider, TTSRequest, TTSResult
from mp_tts_indextts.adapters import detectVersion, getAdapter

logger = getLogger("indextts")

DEFAULT_MAX_TEXT_TOKENS = 120


def ensureRepoOnPath(repoPath: str | None) -> str | None:
    """Prepend an index-tts clone to ``sys.path`` so ``indextts`` is importable."""
    if not repoPath:
        return None
    resolved = resolveModelPath(repoPath)
    if not resolved.is_dir():
        raise ModelPortError(
            "MODEL_NOT_FOUND",
            detail=f"repo_path is not a directory: {resolved}",
            metadata={"repoPath": str(resolved)},
        )
    entry = str(resolved)
    if entry not in sys.path:
        sys.path.insert(0, entry)
    return entry


class IndexTTSProvider(TTSProvider):
    """TTS provider backed by an IndexTTS checkpoint directory."""

    modality = "tts"

    async def load(self) -> None:
        config = self.spec.config
        rawPath = config.get("model_path")
        if not rawPath:
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail="config.model_path is required (IndexTTS checkpoint directory)",
                metadata={"berthId": self.spec.id},
            )
        modelDir = resolveModelPath(rawPath)
        if not modelDir.is_dir():
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail=f"model directory not found: {modelDir}",
                metadata={"modelPath": str(modelDir), "berthId": self.spec.id},
            )

        version = config.get("version") or "auto"
        if str(version).lower() == "auto":
            version = detectVersion(modelDir)
        self.adapter = getAdapter(str(version))
        self.modelDir = modelDir
        self.repoPath = ensureRepoOnPath(config.get("repo_path"))
        self.model = self.adapter.createModel(modelDir, config)
        self.defaultVoice = config.get("voice")
        logger.info(
            "indextts.load",
            extra={
                "event": "indextts.load",
                "attrs": {
                    "berthId": self.spec.id,
                    "version": self.adapter.version,
                    "modelPath": str(modelDir),
                    "repoPath": self.repoPath,
                },
            },
        )
        await super().load()

    async def unload(self) -> None:
        self.model = None
        await super().unload()

    # ---- path helpers ---------------------------------------------------
    def resolveVoice(self, voice: str | None) -> str:
        """Resolve the reference audio; relative paths use cwd, then model dir."""
        candidate = voice or self.defaultVoice
        if not candidate:
            raise ModelPortError(
                "INVALID_REQUEST",
                detail="a reference voice is required (payload.voice or config.voice)",
                metadata={"berthId": self.spec.id},
            )
        path = Path(candidate).expanduser()
        if not path.is_absolute():
            local = Path.cwd() / path
            path = local if local.exists() else self.modelDir / path
        if not path.is_file():
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail=f"reference voice not found: {path}",
                metadata={"voice": str(path), "berthId": self.spec.id},
            )
        return str(path)

    def buildOptions(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Merge payload overrides on top of the berth config defaults."""
        config = self.spec.config
        speed = float(payload.get("speed", 1.0) or 1.0)
        durationFactor = payload.get("duration_factor", config.get("duration_factor"))
        if durationFactor is None and self.adapter.supportsDuration and speed != 1.0:
            durationFactor = 1.0 / speed
        if durationFactor is None:
            durationFactor = 1.0
        emoText = payload.get("emo_text", config.get("emo_text"))
        useEmoText = payload.get("use_emo_text", config.get("use_emo_text", emoText is not None))
        return {
            "lang": payload.get("lang") or config.get("lang"),
            "duration_factor": durationFactor,
            "emo_audio_prompt": payload.get("emo_audio_prompt"),
            "emo_alpha": float(payload.get("emo_alpha", config.get("emo_alpha", 1.0))),
            "emo_vector": payload.get("emo_vector"),
            "use_emo_text": bool(useEmoText),
            "emo_text": emoText,
            "use_random": bool(payload.get("use_random", config.get("use_random", False))),
            "verbose": bool(payload.get("verbose", config.get("verbose", False))),
            "max_text_tokens_per_segment": int(
                payload.get(
                    "max_text_tokens_per_segment",
                    config.get("max_text_tokens_per_segment", DEFAULT_MAX_TEXT_TOKENS),
                )
            ),
        }

    # ---- synthesis ------------------------------------------------------
    async def synthesize(self, req: TTSRequest) -> TTSResult:
        if self.model is None:
            raise RuntimeError("model not loaded")
        voice = self.resolveVoice(req.voice)
        return self.runInference(req.text, voice, self.buildOptions({"speed": req.speed}))

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.model is None:
            raise RuntimeError("model not loaded")
        voice = self.resolveVoice(payload.get("voice"))
        result = self.runInference(payload.get("text", ""), voice, self.buildOptions(payload))
        return {
            "audio_b64": base64.b64encode(result.audio).decode("ascii"),
            "mime": result.mime,
        }

    def runInference(self, text: str, voice: str, options: dict[str, Any]) -> TTSResult:
        """Run upstream inference into a temp wav and read it back as bytes."""
        if not text:
            raise ModelPortError(
                "INVALID_REQUEST",
                detail="text must not be empty",
                metadata={"berthId": self.spec.id},
            )
        handle, outPath = tempfile.mkstemp(prefix="mp-indextts-", suffix=".wav")
        os.close(handle)
        try:
            self.adapter.synthesize(self.model, voice, text, outPath, options)
            audio = Path(outPath).read_bytes()
        except ModelPortError:
            raise
        except Exception as exc:
            raise ModelPortError(
                "INFERENCE_FAILED",
                detail=f"IndexTTS inference failed: {exc}",
                metadata={"berthId": self.spec.id, "version": self.adapter.version},
            ) from exc
        finally:
            Path(outPath).unlink(missing_ok=True)
        if not audio:
            raise ModelPortError(
                "INFERENCE_FAILED",
                detail="IndexTTS produced an empty audio file",
                metadata={"berthId": self.spec.id},
            )
        return TTSResult(audio=audio, mime="audio/wav")


class IndexTTSProviderPlugin(Plugin):
    name = "mp-tts-indextts"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("indextts", lambda context, spec: IndexTTSProvider(context, spec))


__all__ = ["IndexTTSProvider", "IndexTTSProviderPlugin"]