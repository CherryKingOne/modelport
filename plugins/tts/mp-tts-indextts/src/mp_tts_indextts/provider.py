"""IndexTTS provider: one plugin for the whole IndexTTS family.

The upstream ``indextts`` package cannot be a ModelPort dependency: it is not on
PyPI and pins ``requires-python >=3.10,<3.12`` while ModelPort needs ``>=3.12``.
So the plugin provisions a private virtualenv per IndexTTS version on first dock
and talks to a self-contained worker inside it over newline-delimited JSON.

The user never clones anything. Docking is the whole story::

    mp dock --id tts-1 --modality tts --provider indextts \
      --model-path /data/models/IndexTTS-2.5

The first dock downloads the upstream package (cached afterwards under
``~/.modelport/runtimes/indextts-<version>``); later docks reuse it.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from mp_kernel import Plugin
from mp_kernel.errors import ModelPortError
from mp_kernel.logging import getLogger
from mp_runtime.base import resolveModelPath
from mp_seams.tts import TTSProvider, TTSRequest, TTSResult
from mp_tts_indextts.adapters import detectVersion
from mp_tts_indextts.runtime import RuntimeManager

logger = getLogger("indextts")

DEFAULT_MAX_TEXT_TOKENS = 120
WORKER_PATH = Path(__file__).resolve().parent / "worker.py"
READY_TIMEOUT = 3600


class IndexTTSProvider(TTSProvider):
    """TTS provider backed by an isolated IndexTTS runtime."""

    modality = "tts"

    def report(self, stage: str, percent: float, detail: str = "") -> None:
        """Forward a load stage to the berth manager (no-op without one)."""
        manager = getattr(self.ctx, "get", None)
        if manager is None:
            return
        try:
            berth = self.ctx.get("berth")
        except KeyError:
            return
        reporter = getattr(berth, "report", None)
        if reporter is not None:
            reporter(self.spec.id, stage, percent, detail)

    async def load(self) -> None:
        config = self.spec.config
        self.report("resolving model path", 5, "checking config.model_path")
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
        self.report("detected version", 10, f"index-tts {version}")

        self.modelDir = modelDir
        self.defaultVoice = config.get("voice")
        self.runtime = RuntimeManager(
            version=str(version),
            runtimeRoot=config.get("runtime_root"),
            repoPath=config.get("repo_path"),
            pythonVersion=config.get("python_version"),
            indexUrl=config.get("index_url"),
            progress=self.report,
            python=config.get("python"),
        )
        self.report("provisioning runtime", 20, f"venv {self.runtime.runtimeDir}")
        self.python = self.runtime.ensure()

        self.report("starting worker", 70, "loading upstream model")
        self.process = self.startWorker(config)
        self.report("ready", 95, "worker responded")
        logger.info(
            "indextts.load",
            extra={
                "event": "indextts.load",
                "attrs": {
                    "berthId": self.spec.id,
                    "version": self.runtime.version,
                    "modelPath": str(modelDir),
                    "runtimeDir": str(self.runtime.runtimeDir),
                },
            },
        )
        await super().load()

    async def unload(self) -> None:
        self.stopWorker()
        self.process = None
        await super().unload()

    # ---- worker lifecycle -----------------------------------------------
    def workerConfig(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "model_dir": str(self.modelDir),
            "version": self.runtime.version,
            "options": {
                key: config[key]
                for key in (
                    "use_bf16",
                    "use_fp16",
                    "use_cuda_kernel",
                    "use_deepspeed",
                    "use_accel",
                    "use_torch_compile",
                    "use_qwen_emo",
                    "device",
                )
                if key in config
            },
        }

    def startWorker(self, config: dict[str, Any]) -> subprocess.Popen:
        payload = json.dumps(self.workerConfig(config), ensure_ascii=False)
        process = subprocess.Popen(
            [str(self.python), str(WORKER_PATH), payload],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=None,
            text=True,
            bufsize=1,
        )
        ready = self.readReply(process, timeout=READY_TIMEOUT)
        if not ready.get("ok"):
            self.stopWorker()
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=f"IndexTTS runtime failed to start: {ready.get('error')}",
                metadata={"version": self.runtime.version, "berthId": self.spec.id},
            )
        return process

    def stopWorker(self) -> None:
        process = getattr(self, "process", None)
        if process is None:
            return
        try:
            if process.stdin is not None:
                process.stdin.write(json.dumps({"op": "quit"}) + "\n")
                process.stdin.flush()
            process.wait(timeout=30)
        except Exception:
            process.kill()
        finally:
            self.process = None

    def readReply(self, process: subprocess.Popen, timeout: int) -> dict[str, Any]:
        """Read one JSON line from the worker, guarded by a timeout."""
        import select

        if process.stdout is None:
            raise ModelPortError("BERTH_LOAD_FAILED", detail="worker stdout is not available")
        ready, _, _ = select.select([process.stdout], [], [], timeout)
        if not ready:
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=f"IndexTTS worker timed out after {timeout}s (first load downloads the runtime)",
                metadata={"version": self.runtime.version},
            )
        line = process.stdout.readline()
        if not line:
            raise ModelPortError("BERTH_LOAD_FAILED", detail="IndexTTS worker exited unexpectedly")
        return json.loads(line)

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
        supportsDuration = self.runtime.version == "2.5"
        if durationFactor is None and supportsDuration and speed != 1.0:
            durationFactor = 1.0 / speed
        if durationFactor is None:
            durationFactor = 1.0
        emoText = payload.get("emo_text", config.get("emo_text"))
        useEmoText = payload.get("use_emo_text", config.get("use_emo_text", emoText is not None))
        return {
            "lang": payload.get("lang") or config.get("lang"),
            "duration_factor": durationFactor,
            "emo_audio_prompt": payload.get("emo_audio_prompt"),
            "emo_alpha": float(payload.get("emo_alpha") or config.get("emo_alpha") or 1.0),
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
        voice = self.resolveVoice(req.voice)
        return self.runInference(req.text, voice, self.buildOptions({"speed": req.speed}))

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        voice = self.resolveVoice(payload.get("voice"))
        result = self.runInference(payload.get("text", ""), voice, self.buildOptions(payload))
        return {
            "audio_b64": base64.b64encode(result.audio).decode("ascii"),
            "mime": result.mime,
        }

    def runInference(self, text: str, voice: str, options: dict[str, Any]) -> TTSResult:
        """Send one request to the worker and read back the produced wav."""
        if self.process is None:
            raise RuntimeError("model not loaded")
        if not text:
            raise ModelPortError(
                "INVALID_REQUEST",
                detail="text must not be empty",
                metadata={"berthId": self.spec.id},
            )
        request = {"op": "synthesize", "text": text, "voice": voice, "options": options}
        try:
            self.process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
        except (BrokenPipeError, AttributeError) as exc:
            raise ModelPortError(
                "INFERENCE_FAILED",
                detail=f"IndexTTS worker is gone: {exc}",
                metadata={"berthId": self.spec.id},
            ) from exc

        reply = self.readReply(self.process, timeout=READY_TIMEOUT)
        if not reply.get("ok"):
            reason = reply.get("reason", "INFERENCE_FAILED")
            raise ModelPortError(
                reason if reason in ("INVALID_REQUEST", "MODEL_NOT_FOUND") else "INFERENCE_FAILED",
                detail=f"IndexTTS inference failed: {reply.get('error')}",
                metadata={"berthId": self.spec.id, "version": self.runtime.version},
            )
        audioPath = Path(reply["audio"])
        try:
            audio = audioPath.read_bytes()
        finally:
            audioPath.unlink(missing_ok=True)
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


def preflight(config: dict[str, Any]) -> dict[str, Any]:
    """Report what a dock would need, without provisioning anything.

    Lets the CLI answer "will this work?" before a multi-minute first load.
    """
    report: dict[str, Any] = {"ok": True, "checks": []}

    def add(name: str, ok: bool, detail: str) -> None:
        report["checks"].append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            report["ok"] = False

    rawPath = config.get("model_path")
    if not rawPath:
        add("model_path", False, "config.model_path is required")
        return report
    modelDir = resolveModelPath(rawPath)
    add("model_path", modelDir.is_dir(), str(modelDir))
    if not modelDir.is_dir():
        return report

    version = config.get("version") or "auto"
    if str(version).lower() == "auto":
        version = detectVersion(modelDir)
    add("version", True, f"{version} (auto-detected)" if config.get("version") in (None, "auto") else str(version))

    manager = RuntimeManager(
        version=str(version),
        runtimeRoot=config.get("runtime_root"),
        repoPath=config.get("repo_path"),
        pythonVersion=config.get("python_version"),
        indexUrl=config.get("index_url"),
        python=config.get("python"),
    )
    add("runtime_cached", manager.marker.is_file(), str(manager.runtimeDir))

    repoVenv = manager.repoVenvPython()
    add("repo_venv", repoVenv is not None, str(repoVenv) if repoVenv else "no .venv in repo_path")

    if config.get("python"):
        configured = Path(str(config["python"])).expanduser()
        add("python", configured.is_file(), f"{configured} (config.python)")
    elif repoVenv is not None:
        add("python", True, f"{repoVenv} (from repo .venv)")
    else:
        system = manager.findSystemPython()
        add("python", system is not None, system or f"uv will download {manager.pythonVersion}")

    add("uv", shutil.which("uv") is not None, shutil.which("uv") or "not found in PATH")
    add("spec", True, manager.spec())

    # A reusable interpreter means no provisioning is needed at all.
    reusable = bool(config.get("python")) or repoVenv is not None or manager.marker.is_file()
    if reusable:
        report["reusable"] = True
        for check in report["checks"]:
            if check["name"] in ("runtime_cached", "repo_venv", "python"):
                check["ok"] = True
        report["ok"] = all(check["ok"] for check in report["checks"])
    return report


__all__ = ["IndexTTSProvider", "IndexTTSProviderPlugin", "preflight"]