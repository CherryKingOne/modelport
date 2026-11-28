"""Version adapters for the IndexTTS model family.

One plugin serves every IndexTTS release. The only thing that differs between
releases is the import path of the inference class, its constructor arguments
and the keyword arguments accepted by ``infer``. Each adapter captures exactly
that difference, so the provider code stays version agnostic.

Supported releases:

===============  ==========================  ======================
version          import                       notes
===============  ==========================  ======================
``1`` / ``1.5``  ``indextts.infer``           positional ``infer``
``2``            ``indextts.infer_v2``        emotion controls
``2.5``          ``indextts.infer_v2_5``      ``lang`` + ``duration_factor``
===============  ==========================  ======================
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from mp_kernel.errors import ModelPortError


class IndexTTSAdapter:
    """Base class: maps one IndexTTS release onto a uniform call shape."""

    version: str = "unknown"
    moduleName: str = ""
    className: str = ""
    supportsLang: bool = False
    supportsDuration: bool = False
    defaultLang: str = "ZH"

    # ---- model construction -------------------------------------------
    @classmethod
    def modelClass(cls) -> Any:
        try:
            module = importlib.import_module(cls.moduleName)
        except ImportError as exc:
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=(
                    f"cannot import '{cls.moduleName}'. Install the official index-tts "
                    "repo, or set config.repo_path to a local clone."
                ),
                metadata={"module": cls.moduleName, "version": cls.version},
            ) from exc
        target = getattr(module, cls.className, None)
        if target is None:
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=f"'{cls.moduleName}' has no attribute '{cls.className}'",
                metadata={"module": cls.moduleName, "version": cls.version},
            )
        return target

    @classmethod
    def createModel(cls, modelDir: Path, config: dict[str, Any]) -> Any:
        raise NotImplementedError

    # ---- inference ------------------------------------------------------
    @classmethod
    def synthesize(
        cls,
        model: Any,
        voice: str,
        text: str,
        outPath: str,
        options: dict[str, Any],
    ) -> Any:
        raise NotImplementedError

    # ---- helpers --------------------------------------------------------
    @classmethod
    def cfgPath(cls, modelDir: Path) -> str:
        return str(modelDir / "config.yaml")

    @classmethod
    def pick(cls, config: dict[str, Any], key: str, default: Any) -> Any:
        value = config.get(key, default)
        return default if value is None else value


class IndexTTSV1Adapter(IndexTTSAdapter):
    """IndexTTS 1.0 / 1.5: ``indextts.infer.IndexTTS`` with positional infer."""

    version = "1.5"
    moduleName = "indextts.infer"
    className = "IndexTTS"

    @classmethod
    def createModel(cls, modelDir: Path, config: dict[str, Any]) -> Any:
        return cls.modelClass()(model_dir=str(modelDir), cfg_path=cls.cfgPath(modelDir))

    @classmethod
    def synthesize(
        cls,
        model: Any,
        voice: str,
        text: str,
        outPath: str,
        options: dict[str, Any],
    ) -> Any:
        return model.infer(voice, text, outPath)


class IndexTTSV2Adapter(IndexTTSAdapter):
    """IndexTTS 2: ``indextts.infer_v2.IndexTTS2`` with emotion controls."""

    version = "2"
    moduleName = "indextts.infer_v2"
    className = "IndexTTS2"

    @classmethod
    def createModel(cls, modelDir: Path, config: dict[str, Any]) -> Any:
        return cls.modelClass()(
            cfg_path=cls.cfgPath(modelDir),
            model_dir=str(modelDir),
            use_fp16=bool(cls.pick(config, "use_fp16", False)),
            use_cuda_kernel=cls.pick(config, "use_cuda_kernel", False),
            use_deepspeed=bool(cls.pick(config, "use_deepspeed", False)),
        )

    @classmethod
    def synthesize(
        cls,
        model: Any,
        voice: str,
        text: str,
        outPath: str,
        options: dict[str, Any],
    ) -> Any:
        return model.infer(
            spk_audio_prompt=voice,
            text=text,
            output_path=outPath,
            emo_audio_prompt=options.get("emo_audio_prompt"),
            emo_alpha=float(options.get("emo_alpha") or 1.0),
            emo_vector=options.get("emo_vector"),
            use_emo_text=bool(options.get("use_emo_text", False)),
            emo_text=options.get("emo_text"),
            use_random=bool(options.get("use_random", False)),
            verbose=bool(options.get("verbose", False)),
            max_text_tokens_per_segment=int(options.get("max_text_tokens_per_segment", 120)),
        )


class IndexTTSV25Adapter(IndexTTSV2Adapter):
    """IndexTTS 2.5: adds ``lang`` and ``duration_factor`` on top of v2."""

    version = "2.5"
    moduleName = "indextts.infer_v2_5"
    className = "IndexTTS2"
    supportsLang = True
    supportsDuration = True

    @classmethod
    def createModel(cls, modelDir: Path, config: dict[str, Any]) -> Any:
        return cls.modelClass()(
            cfg_path=cls.cfgPath(modelDir),
            model_dir=str(modelDir),
            use_bf16=bool(cls.pick(config, "use_bf16", False)),
            use_cuda_kernel=cls.pick(config, "use_cuda_kernel", None),
            use_deepspeed=bool(cls.pick(config, "use_deepspeed", False)),
            use_accel=bool(cls.pick(config, "use_accel", False)),
            use_torch_compile=bool(cls.pick(config, "use_torch_compile", False)),
            use_qwen_emo=bool(cls.pick(config, "use_qwen_emo", False)),
            device=cls.pick(config, "device", None),
        )

    @classmethod
    def synthesize(
        cls,
        model: Any,
        voice: str,
        text: str,
        outPath: str,
        options: dict[str, Any],
    ) -> Any:
        return model.infer(
            spk_audio_prompt=voice,
            text=text,
            output_path=outPath,
            lang=options.get("lang") or cls.defaultLang,
            duration_factor=float(options.get("duration_factor") or 1.0),
            emo_audio_prompt=options.get("emo_audio_prompt"),
            emo_alpha=float(options.get("emo_alpha") or 1.0),
            emo_vector=options.get("emo_vector"),
            use_emo_text=bool(options.get("use_emo_text", False)),
            emo_text=options.get("emo_text"),
            use_random=bool(options.get("use_random", False)),
            verbose=bool(options.get("verbose", False)),
            max_text_tokens_per_segment=int(options.get("max_text_tokens_per_segment", 120)),
        )


ADAPTERS: tuple[type[IndexTTSAdapter], ...] = (
    IndexTTSV25Adapter,
    IndexTTSV2Adapter,
    IndexTTSV1Adapter,
)


def detectVersion(modelDir: Path) -> str:
    """Best-effort version detection from the model directory layout."""
    if (modelDir / "codec.pth").is_file():
        return "2.5"
    if (modelDir / "bpe.model").is_file():
        return "1.5"
    if (modelDir / "config.yaml").is_file():
        return "2"
    return "2.5"


def getAdapter(version: str) -> IndexTTSAdapter:
    """Resolve an adapter class from a version string (``auto`` sniffs the dir)."""
    wanted = (version or "auto").strip().lower()
    for adapter in ADAPTERS:
        if wanted == adapter.version:
            return adapter
    if wanted in ("1", "1.0"):
        return IndexTTSV1Adapter
    raise ModelPortError(
        "ENGINE_UNSUPPORTED",
        detail=f"unsupported IndexTTS version: {version}",
        metadata={"version": version, "supported": ["1", "1.5", "2", "2.5", "auto"]},
    )


__all__ = [
    "IndexTTSAdapter",
    "IndexTTSV1Adapter",
    "IndexTTSV2Adapter",
    "IndexTTSV25Adapter",
    "ADAPTERS",
    "detectVersion",
    "getAdapter",
]