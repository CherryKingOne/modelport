# 代码规则（Kilo 代理强制）

本文件为代理强制规则，完整说明见 `docs/rules/CODE_RULES.md`。

1. **类 / 函数禁止以 `_` 开头**：类名、函数名、方法名不得以 `_` 开头（Python 魔术方法 `__init__` 等除外）。
2. **禁止相对导入**：导入必须写完整包路径，禁止 `from .` / `from ..` / `import .` 等相对导入。

提交/结束前运行：`uv run python scripts/check_rules.py`，必须输出 `OK`。