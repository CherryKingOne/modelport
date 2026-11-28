"""Profile loader: reads a YAML deployment profile into plugin entries.

Profile format (deployment-level, see ``profiles/*.yml``)::

    plugins:
      - name: mp-berth
      - name: mp-provider-echo
        config: {}
      - name: mp-route
        disabled: true
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import yaml


@dataclass
class PluginEntry:
    name: str
    config: dict[str, Any] = field(default_factory=dict)
    disabled: bool = False


def load_profile(path: str) -> list[PluginEntry]:
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    entries: list[PluginEntry] = []
    for item in data.get("plugins", []) or []:
        entries.append(
            PluginEntry(
                name=item["name"],
                config=item.get("config") or {},
                disabled=bool(item.get("disabled", False)),
            )
        )
    return entries