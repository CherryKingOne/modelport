"""Rule checker for ModelPort code rules.

Rules enforced:
1. Classes / functions / methods must not start with an underscore
   (Python dunder methods such as ``__init__`` are exempt).
2. Relative imports (``from .`` / ``from ..`` / ``import .``) are forbidden;
   imports must use a full package path.

Run: uv run python scripts/check_rules.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ["packages", "apps", "src", "tests", "scripts"]

DEF_UNDERSCORE = re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+(_\w*)")
RELATIVE_IMPORT = re.compile(r"^\s*(?:from\s+\.+|import\s+\.+)")


def iter_python_files():
    for name in SCAN_DIRS:
        base = ROOT / name
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            yield path


def check_file(path: Path) -> list[str]:
    violations: list[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        match = DEF_UNDERSCORE.match(line)
        if match and not match.group(1).startswith("__"):
            violations.append(f"{path}:{lineno}: 下划线开头的类/函数 -> {line.strip()}")
        if RELATIVE_IMPORT.match(line):
            violations.append(f"{path}:{lineno}: 相对导入 -> {line.strip()}")
    return violations


def main() -> int:
    all_violations: list[str] = []
    for path in iter_python_files():
        all_violations.extend(check_file(path))

    if all_violations:
        print(f"发现 {len(all_violations)} 处违规：")
        for item in all_violations:
            print("  " + item)
        return 1

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())