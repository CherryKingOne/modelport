"""Isolated runtime provisioning for the upstream ``indextts`` package.

The upstream project is not on PyPI and pins ``requires-python >=3.10,<3.12``,
which conflicts with ModelPort's own ``>=3.12``. It therefore cannot be a
workspace dependency. Instead the plugin provisions a private virtualenv per
IndexTTS version on first dock and runs inference inside it via a subprocess.

Layout::

    <runtimeRoot>/indextts-2.5/
    ├── bin/python          # Python 3.11 from the managed venv
    └── .mp-installed       # marker: which spec was installed

Nothing is downloaded until the first ``mp dock`` that needs it.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from mp_kernel.errors import ModelPortError
from mp_kernel.logging import getLogger

logger = getLogger("indextts.runtime")

DEFAULT_RUNTIME_ROOT = "~/.modelport/runtimes"
DEFAULT_PYTHON_VERSION = "3.11"
DEFAULT_GIT_REPO = "https://github.com/index-tts/index-tts.git"

# IndexTTS release -> upstream git tag. v1.0 has no tag; 1.x uses v1.5.0.
VERSION_TAGS: dict[str, str] = {
    "1": "v1.5.0",
    "1.0": "v1.5.0",
    "1.5": "v1.5.0",
    "2": "v2.0.0",
    "2.5": "v2.5.0",
}

INSTALL_TIMEOUT = 3600


def versionTag(version: str) -> str:
    tag = VERSION_TAGS.get(str(version).strip())
    if tag is None:
        raise ModelPortError(
            "ENGINE_UNSUPPORTED",
            detail=f"no upstream tag mapped for IndexTTS version: {version}",
            metadata={"version": version, "supported": sorted(VERSION_TAGS)},
        )
    return tag


class RuntimeManager:
    """Creates and caches one isolated venv per IndexTTS version."""

    def __init__(
        self,
        version: str,
        runtimeRoot: str | None = None,
        repoPath: str | None = None,
        pythonVersion: str | None = None,
        indexUrl: str | None = None,
        progress: Any = None,
    ) -> None:
        self.version = str(version)
        self.tag = versionTag(self.version)
        self.repoPath = repoPath
        self.pythonVersion = pythonVersion or DEFAULT_PYTHON_VERSION
        if self.pythonVersion == "auto":
            self.pythonVersion = DEFAULT_PYTHON_VERSION
        self.indexUrl = indexUrl
        self.progress = progress
        root = Path(runtimeRoot or DEFAULT_RUNTIME_ROOT).expanduser()
        self.runtimeDir = root / f"indextts-{self.version}"

    def notify(self, stage: str, percent: float, detail: str = "") -> None:
        if self.progress is not None:
            self.progress(stage, percent, detail)

    # ---- paths ----------------------------------------------------------
    @property
    def python(self) -> Path:
        return self.runtimeDir / "bin" / "python"

    @property
    def marker(self) -> Path:
        return self.runtimeDir / ".mp-installed"

    def spec(self) -> str:
        """The pip requirement string for this runtime."""
        if self.repoPath:
            return f"-e {Path(self.repoPath).expanduser().resolve()}"
        return f"indextts @ git+{DEFAULT_GIT_REPO}@{self.tag}"

    def signature(self) -> str:
        payload = "|".join([self.spec(), self.pythonVersion, self.indexUrl or ""])
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    # ---- provisioning ---------------------------------------------------
    def uvBinary(self) -> str:
        found = shutil.which("uv")
        if found is None:
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail="uv is required to provision the IndexTTS runtime but was not found in PATH",
                metadata={"runtimeDir": str(self.runtimeDir)},
            )
        return found

    def findSystemPython(self) -> str | None:
        """Locate an already-installed Python matching ``pythonVersion``.

        Downloading a standalone interpreter needs network access to GitHub and
        is the single most common first-dock failure, so a local interpreter is
        always preferred when one satisfies the constraint.

        ``pythonVersion`` may also be an explicit interpreter path.
        """
        wanted = self.pythonVersion
        if wanted not in ("auto", "") and Path(wanted).expanduser().is_file():
            return str(Path(wanted).expanduser())
        candidates = [f"python{wanted}", f"python{wanted[0]}.{wanted[1]}"]
        for name in candidates:
            found = shutil.which(name)
            if found:
                return found
        return None

    def run(self, args: list[str], timeout: int) -> subprocess.CompletedProcess:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def runStreaming(self, args: list[str], timeout: int) -> subprocess.CompletedProcess:
        """Run a command, echoing each output line to the server log.

        A first-time install pulls torch and friends for several minutes. Without
        this the server log stays silent and the operator cannot tell progress
        from a hang, so every line is forwarded as it arrives.
        """
        process = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        lines: list[str] = []
        try:
            for line in process.stdout or []:
                text = line.rstrip()
                if text:
                    lines.append(text)
                    logger.info(
                        "indextts.runtime.output",
                        extra={"event": "indextts.runtime.output", "attrs": {"line": text[:300]}},
                    )
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=f"runtime install timed out after {timeout}s",
                metadata={"version": self.version},
            ) from None
        return subprocess.CompletedProcess(args, process.returncode, "\n".join(lines), "")

    def ensure(self) -> Path:
        """Create the venv and install upstream if not already provisioned."""
        if self.marker.is_file() and self.marker.read_text(encoding="utf-8").strip() == self.signature():
            self.notify("runtime cached", 65, str(self.runtimeDir))
            return self.python

        uv = self.uvBinary()
        self.runtimeDir.mkdir(parents=True, exist_ok=True)

        if not self.python.is_file():
            systemPython = self.findSystemPython()
            if systemPython is not None:
                self.notify("creating venv", 25, f"using system {systemPython}")
                logger.info(
                    "indextts.runtime.create",
                    extra={
                        "event": "indextts.runtime.create",
                        "attrs": {
                            "version": self.version,
                            "python": systemPython,
                            "source": "system",
                        },
                    },
                )
                result = self.run(
                    [uv, "venv", "--python", systemPython, str(self.runtimeDir)],
                    timeout=300,
                )
            else:
                self.notify("downloading python", 25, f"cpython {self.pythonVersion}")
                logger.info(
                    "indextts.runtime.create",
                    extra={
                        "event": "indextts.runtime.create",
                        "attrs": {
                            "version": self.version,
                            "python": self.pythonVersion,
                            "source": "uv-managed",
                        },
                    },
                )
                result = self.run(
                    [uv, "venv", "--python", self.pythonVersion, str(self.runtimeDir)],
                    timeout=300,
                )
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "").strip()
                raise ModelPortError(
                    "BERTH_LOAD_FAILED",
                    detail=(
                        "failed to create runtime venv. "
                        f"uv could not provision Python {self.pythonVersion}. "
                        "Install Python 3.11 locally (e.g. `apt install python3.11`), "
                        "set config.python_version to an installed version, or pre-create "
                        f"the venv at {self.runtimeDir}. Original error: {detail[:300]}"
                    ),
                    metadata={
                        "version": self.version,
                        "python": self.pythonVersion,
                        "runtimeDir": str(self.runtimeDir),
                    },
                )

        self.notify("installing indextts", 35, f"{self.tag} (first time only)")
        logger.info(
            "indextts.runtime.install",
            extra={
                "event": "indextts.runtime.install",
                "attrs": {"version": self.version, "spec": self.spec()},
            },
        )
        args = [uv, "pip", "install", "--python", str(self.python), self.spec()]
        if self.indexUrl:
            args[3:3] = ["--extra-index-url", self.indexUrl]
        result = self.runStreaming(args, timeout=INSTALL_TIMEOUT)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=(
                    f"failed to install indextts {self.tag} into {self.runtimeDir}. "
                    f"Original error: {detail[:300]}"
                ),
                metadata={"version": self.version, "spec": self.spec()},
            )

        self.marker.write_text(self.signature(), encoding="utf-8")
        self.notify("runtime installed", 65, str(self.runtimeDir))
        return self.python

    def describe(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "tag": self.tag,
            "runtimeDir": str(self.runtimeDir),
            "spec": self.spec(),
            "provisioned": self.marker.is_file(),
        }


__all__ = [
    "RuntimeManager",
    "versionTag",
    "VERSION_TAGS",
    "DEFAULT_RUNTIME_ROOT",
    "DEFAULT_PYTHON_VERSION",
    "DEFAULT_GIT_REPO",
]