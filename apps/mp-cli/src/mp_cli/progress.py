"""Progress helpers for the ModelPort CLI: download bar and loading spinner."""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path


def formatBytes(size: float) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}PB"


def drawBar(downloaded: int, total: int, start: float) -> None:
    fraction = downloaded / total if total else 0
    width = 30
    filled = int(width * fraction)
    bar = "█" * filled + "░" * (width - filled)
    elapsed = max(time.perf_counter() - start, 0.001)
    speed = downloaded / elapsed
    sys.stderr.write(
        f"\r[{bar}] {fraction * 100:5.1f}% "
        f"{formatBytes(downloaded)}/{formatBytes(total)} "
        f"{formatBytes(speed)}/s"
    )
    sys.stderr.flush()


def downloadFile(url: str, dest: str, name: str | None = None) -> Path:
    """Download ``url`` to ``dest`` with a progress bar. Returns final path."""
    destPath = Path(dest).expanduser()
    if destPath.is_dir() or dest == "":
        destPath.mkdir(parents=True, exist_ok=True)
        destPath = destPath / (name or url.rstrip("/").split("/")[-1] or "download.bin")
    else:
        destPath.parent.mkdir(parents=True, exist_ok=True)

    tempPath = destPath.with_suffix(destPath.suffix + ".part")
    start = time.perf_counter()
    with urllib.request.urlopen(url) as response:  # noqa: S310
        total = int(response.headers.get("Content-Length", 0) or 0)
        downloaded = 0
        with tempPath.open("wb") as handle:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                downloaded += len(chunk)
                if total:
                    drawBar(downloaded, total, start)
    if total:
        sys.stderr.write("\n")
        sys.stderr.flush()
    os.replace(tempPath, destPath)
    return destPath


class Spinner:
    """Indeterminate progress spinner for loading/inference waits."""

    def __init__(self, message: str) -> None:
        self.message = message
        self.stopEvent = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self) -> None:
        frames = "|/-\\"
        index = 0
        while not self.stopEvent.is_set():
            sys.stderr.write(f"\r{frames[index % len(frames)]} {self.message}")
            sys.stderr.flush()
            index += 1
            time.sleep(0.1)

    def __enter__(self) -> "Spinner":
        self.thread.start()
        return self

    def __exit__(self, excType, excValue, traceback) -> None:
        self.stopEvent.set()
        self.thread.join(timeout=1)
        sys.stderr.write("\r" + " " * (len(self.message) + 2) + "\r")
        sys.stderr.flush()


class StageBar:
    """Live stage + percent bar for a long-running dock.

    Polls ``/v1/berths/<id>/progress`` while the dock request is in flight and
    redraws a single-line bar, so a multi-minute first load is not a black box.
    """

    def __init__(self, berthId: str, host: str, port: int) -> None:
        self.berthId = berthId
        self.host = host
        self.port = port
        self.stopEvent = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.lastLine = ""
        self.started = time.perf_counter()

    def fetch(self) -> dict:
        """GET the live progress entry; any failure degrades to an empty dict."""
        url = f"http://{self.host}:{self.port}/v1/berths/{self.berthId}/progress"
        try:
            with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310
                return json.loads(response.read().decode("utf-8"))
        except Exception:
            return {}

    def render(self, stage: str, percent: float, detail: str) -> None:
        width = 24
        filled = int(width * max(0.0, min(100.0, percent)) / 100)
        bar = "█" * filled + "░" * (width - filled)
        elapsed = time.perf_counter() - self.started
        line = f"[{bar}] {percent:5.1f}% {stage}  {elapsed:5.1f}s"
        if detail:
            line += f" — {detail}"
        if line != self.lastLine:
            sys.stderr.write("\r" + line.ljust(82))
            sys.stderr.flush()
            self.lastLine = line

    def run(self) -> None:
        while not self.stopEvent.is_set():
            entry = self.fetch()
            if entry:
                self.render(
                    entry.get("stage", "loading"),
                    float(entry.get("percent", 0.0)),
                    entry.get("detail", ""),
                )
            time.sleep(0.5)

    def __enter__(self) -> "StageBar":
        self.thread.start()
        return self

    def __exit__(self, excType, excValue, traceback) -> None:
        self.stopEvent.set()
        self.thread.join(timeout=1)
        entry = self.fetch()
        if entry and entry.get("stage") not in ("docked", "unknown"):
            self.render(entry.get("stage", ""), float(entry.get("percent", 0.0)), entry.get("detail", ""))
        sys.stderr.write("\n")
        sys.stderr.flush()


__all__ = ["downloadFile", "Spinner", "StageBar", "formatBytes", "drawBar"]