# ModelPort 代码规则（强制）

> 适用范围：`packages/`、`apps/`、`src/`、`tests/`、`scripts/` 下所有 Python 代码。
> 校验脚本：`uv run python scripts/check_rules.py`（CI 与提交前必须 0 违规）。

---

## 规则 1：类 / 函数禁止以下划线 `_` 开头

**要求**
- 类名、函数名、方法名一律**不得以 `_` 开头**。
- 目的：避免用「私有约定」隐藏符号，导致全局检索、文件定位、跨文件修改困难。

**例外**
- Python 魔术方法不受此限：`__init__`、`__call__`、`__enter__` 等。
- 实例属性 / 局部变量不强制（推荐也不加 `_` 前缀，如用 `self.config` 而非 `self._config`）。

**反例 / 正例**

```python
# 反例
def _api(...): ...
class _Helper: ...

# 正例
def apiRequest(...): ...
class Helper: ...
```

---

## 规则 2：禁止相对导入（`.` / `..`），必须使用完整路径

**要求**
- 导入必须写**完整包路径**，从包名开始。
- 禁止 `from . import x`、`from .model import Y`、`from ..pkg import Z`、`import .x` 等相对导入。
- 目的：导入来源一目了然，文件定位清晰，便于检索与修改。

**反例 / 正例**

```python
# 反例（相对导入）
from .events import EventBus
from .model import ModelService
from ..registry import Berth

# 正例（绝对导入，完整路径）
from mp_kernel.events import EventBus
from mp_seams.model import ModelService
from mp_berth.registry import Berth
```

> 说明：即使在同一包内部跨模块，也使用绝对导入（从包名开始），不使用 `.`。

---

## 提交前自检

```bash
uv run python scripts/check_rules.py
```

输出 `OK` 表示无违规；有违规会列出 `文件:行号` 并以非 0 退出。