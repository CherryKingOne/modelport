"""Acceptance test for the IndexTTS provider plugin (no upstream model needed).

Covers version sniffing, adapter selection, runtime provisioning specs, config
validation and the payload -> options mapping. The upstream ``indextts`` package
is never imported and no virtualenv is created here.

Run: uv run python tests/test_indextts_plugin.py
"""

import asyncio
import tempfile
from pathlib import Path

from mp_berth import BerthPlugin
from mp_kernel import Context
from mp_kernel.errors import ModelPortError
from mp_seams.model import ModelSpec
from mp_tts_indextts import IndexTTSProviderPlugin, RuntimeManager, detectVersion, getAdapter, versionTag
from mp_tts_indextts.adapters import IndexTTSV1Adapter, IndexTTSV2Adapter, IndexTTSV25Adapter
from mp_tts_indextts.provider import IndexTTSProvider


def makeModelDir(files: list[str]) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="mp-indextts-test-"))
    for name in files:
        (directory / name).write_text("stub", encoding="utf-8")
    return directory


def makeProvider(version: str = "2.5") -> IndexTTSProvider:
    modelDir = makeModelDir(["codec.pth"])
    provider = IndexTTSProvider(
        None,
        ModelSpec(
            id="t",
            modality="tts",
            provider="indextts",
            config={"model_path": str(modelDir), "version": version},
        ),
    )
    provider.modelDir = modelDir
    provider.defaultVoice = None
    provider.runtime = RuntimeManager(version, runtimeRoot="/tmp/kilo2/test-runtimes")
    return provider


def testDetectVersion() -> None:
    assert detectVersion(makeModelDir(["codec.pth", "gpt.pth"])) == "2.5"
    assert detectVersion(makeModelDir(["bpe.model", "gpt.pth"])) == "1.5"
    assert detectVersion(makeModelDir(["config.yaml"])) == "2"


def testGetAdapter() -> None:
    assert getAdapter("2.5") is IndexTTSV25Adapter
    assert getAdapter("2") is IndexTTSV2Adapter
    assert getAdapter("1.5") is IndexTTSV1Adapter
    assert getAdapter("1") is IndexTTSV1Adapter
    try:
        getAdapter("9.9")
    except ModelPortError as exc:
        assert exc.reason == "ENGINE_UNSUPPORTED"
    else:
        raise AssertionError("unsupported version must raise")


def testAdapterCapabilities() -> None:
    assert IndexTTSV25Adapter.supportsLang is True
    assert IndexTTSV25Adapter.supportsDuration is True
    assert IndexTTSV2Adapter.supportsLang is False
    assert IndexTTSV1Adapter.supportsDuration is False


def testVersionTags() -> None:
    assert versionTag("1") == "v1.5.0"
    assert versionTag("1.5") == "v1.5.0"
    assert versionTag("2") == "v2.0.0"
    assert versionTag("2.5") == "v2.5.0"


def testRuntimeSpec() -> None:
    manager = RuntimeManager("2.5")
    assert manager.tag == "v2.5.0"
    assert "git+https://github.com/index-tts/index-tts.git@v2.5.0" in manager.spec()
    assert manager.runtimeDir.name == "indextts-2.5"

    local = RuntimeManager("2.5", repoPath="/tmp/kilo2/fake-index")
    assert local.spec().startswith("-e /tmp/kilo2/fake-index")


def testRepoVenvReuse() -> None:
    """A clone with its own .venv is reused instead of provisioning a new one."""
    repo = Path(tempfile.mkdtemp(prefix="mp-indextts-repo-"))
    venvPython = repo / ".venv" / "bin" / "python"
    venvPython.parent.mkdir(parents=True)
    venvPython.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    venvPython.chmod(0o755)

    manager = RuntimeManager("2.5", repoPath=str(repo))
    assert manager.repoVenvPython() == venvPython

    # No .venv -> nothing to reuse.
    bare = RuntimeManager("2.5", repoPath=str(Path(tempfile.mkdtemp(prefix="mp-indextts-bare-"))))
    assert bare.repoVenvPython() is None


async def testMissingModelPath() -> None:
    ctx = Context()
    ctx.plugin(BerthPlugin())
    ctx.plugin(IndexTTSProviderPlugin())
    berth = ctx.get("berth")
    assert "indextts" in berth.available_providers()
    try:
        await berth.dock(ModelSpec(id="t1", modality="tts", provider="indextts"))
    except ModelPortError as exc:
        assert exc.reason == "MODEL_NOT_FOUND"
    else:
        raise AssertionError("missing model_path must raise")
    await ctx.dispose()


async def testUnknownVersion() -> None:
    ctx = Context()
    ctx.plugin(BerthPlugin())
    ctx.plugin(IndexTTSProviderPlugin())
    berth = ctx.get("berth")
    modelDir = makeModelDir(["codec.pth"])
    try:
        await berth.dock(
            ModelSpec(
                id="t2",
                modality="tts",
                provider="indextts",
                config={"model_path": str(modelDir), "version": "9.9"},
            )
        )
    except ModelPortError as exc:
        assert exc.reason == "ENGINE_UNSUPPORTED"
    else:
        raise AssertionError("unknown version must raise")
    await ctx.dispose()


async def testMissingVoice() -> None:
    provider = makeProvider()
    try:
        await provider.invoke({"text": "hi"})
    except ModelPortError as exc:
        assert exc.reason == "INVALID_REQUEST"
    else:
        raise AssertionError("missing voice must raise")


async def testOptionsMapping() -> None:
    provider = makeProvider()

    options = provider.buildOptions({"speed": 2.0, "lang": "EN"})
    assert options["lang"] == "EN"
    assert options["duration_factor"] == 0.5

    options = provider.buildOptions({"emo_text": "委屈巴巴"})
    assert options["use_emo_text"] is True
    assert options["emo_text"] == "委屈巴巴"
    assert options["max_text_tokens_per_segment"] == 120

    # regression: duration_factor must never stay None (float(None) crashes)
    assert provider.buildOptions({})["duration_factor"] == 1.0


async def main() -> None:
    testDetectVersion()
    testGetAdapter()
    testAdapterCapabilities()
    testVersionTags()
    testRuntimeSpec()
    testRepoVenvReuse()
    await testMissingModelPath()
    await testUnknownVersion()
    await testMissingVoice()
    await testOptionsMapping()
    print("indextts plugin test OK")


if __name__ == "__main__":
    asyncio.run(main())