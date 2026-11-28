"""CLI configuration loading and priority resolution.

Priority: CLI flags > environment variables > config file > defaults.

Config file: ``~/.config/modelport/config.yml`` (override with ``MP_CONFIG``).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "modelport" / "config.yml"

CONFIG_KEYS: dict[str, tuple[str, Any]] = {
    "host": ("MP_HOST", "127.0.0.1"),
    "port": ("MP_PORT", 8000),
    "profile": ("MP_PROFILE", "profiles/base.yml"),
    "log_level": ("MP_LOG_LEVEL", "INFO"),
    "log_format": ("MP_LOG_FORMAT", "json"),
    "access_log": ("MP_ACCESS_LOG", "json"),
    "log_file": ("MP_LOG_FILE", ""),
}


def configPath() -> Path:
    return Path(os.getenv("MP_CONFIG", str(DEFAULT_CONFIG_PATH)))


def loadConfig() -> dict[str, Any]:
    path = configPath()
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def applyConfig(args) -> None:
    """Fill unset args from env / config file / defaults."""
    fileConfig = loadConfig()
    for attribute, (envName, fallback) in CONFIG_KEYS.items():
        if getattr(args, attribute, None) is not None:
            continue
        value = os.getenv(envName)
        if value is None:
            value = fileConfig.get(attribute, fallback)
        if attribute == "port":
            value = int(value)
        setattr(args, attribute, value)


__all__ = ["configPath", "loadConfig", "applyConfig", "CONFIG_KEYS"]