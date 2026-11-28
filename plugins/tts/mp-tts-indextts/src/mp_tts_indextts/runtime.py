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
    ) -> None:
        self.version = str(version)
        self.tag = versionTag(self.version)
        self.repoPath = repoPath
        self.pythonVersion = pythonVersion or DEFAULT_PYTHON_VERSION
        self.indexUrl = indexUrl
        root = Path(runtimeRoot or DEFAULT_RUNTIME_ROOT).expanduser()
        self.runtimeDir = root / f"indextts-{self.version}"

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

    def run(self, args: list[str], timeout: int) -> subprocess.CompletedProcess:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def ensure(self) -> Path:
        """Create the venv and install upstream if not already provisioned."""
        if self.marker.is_file() and self.marker.read_text(encoding="utf-8").strip() == self.signature():
            return self.python

        uv = self.uvBinary()
        self.runtimeDir.mkdir(parents=True, exist_ok=True)

        if not self.python.is_file():
            logger.info(
                "indextts.runtime.create",
                extra={
                    "event": "indextts.runtime.create",
                    "attrs": {"version": self.version, "python": self.pythonVersion},
                },
            )
            result = self.run(
                [uv, "venv", "--python", self.pythonVersion, str(self.runtimeDir)],
                timeout=300,
            )
            if result.returncode != 0:
                raise ModelPortError(
                    "BERTH_LOAD_FAILED",
                    detail=f"failed to create runtime venv: {result.stderr.strip()[:400]}",
                    metadata={"version": self.version, "python": self.pythonVersion},
                )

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
        result = self.run(args, timeout=INSTALL_TIMEOUT)
        if result.returncode != 0:
            raise ModelPortError(
                "BERTH_LOAD_FAILED",
                detail=f"failed to install indextts {self.tag}: {result.stderr.strip()[:400]}",
                metadata={"version": self.version, "spec": self.spec()},
            )

        self.marker.write_text(self.signature(), encoding="utf-8")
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