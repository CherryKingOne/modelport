---
name: modelport-observability
description: Use when writing or reviewing any ModelPort code (provider, route, berth, runtime worker) to enforce the observability protocol — ModelPortError locator codes, structured JSON logs with request_id/trace_id/locator/source, gen_ai inference fields, and mp: Prometheus metrics.
---

# ModelPort 可观测协议（强制）

新增/修改任何 ModelPort 代码时必须遵守。完整文档：`docs/standards/OBSERVABILITY_PROTOCOL.md`。

## 1. 错误：统一 ModelPortError

```python
from mp_kernel.errors import ModelPortError

raise ModelPortError(
    "BERTH_NOT_FOUND",
    detail=f"berth '{berth_id}' does not exist",
    metadata={"berthId": berth_id},
)
```

- 定位码格式：`{httpStatus}-{random6}-{REASON}`（如 `404-A1B2C3-BERTH_NOT_FOUND`）。
- 新原因码先登记到 `packages/mp-kernel/src/mp_kernel/errors.py` 的 `ERROR_CATALOG`，并更新 `docs/standards/ERROR_CODES.md`。
- 禁止 `raise HTTPException(...)`。

## 2. 日志：结构化 JSON

```python
from mp_kernel.logging import getLogger

logger = getLogger("berth")
logger.info("berth.dock", extra={
    "event": "berth.dock",
    "attrs": {"berthId": spec.id, "modality": spec.modality, "provider": spec.provider},
})
```

- 必带字段自动补齐：`timestamp/level/service/event/message/request_id/locator/trace_id/source`。
- 推理日志必须带 `genAi`：`gen_ai.system/operation.name/request.model/usage.input_tokens/usage.output_tokens`。
- 禁止 `print`、禁止拼接字符串、必须脱敏。
- 事件名英文点分：`http.access`、`http.error`、`inference.invoke`、`berth.dock`、`berth.depart`。

## 3. 指标：mp: 前缀

```python
metrics.inc("mp:request_total", 1, modality=modality, provider=provider, status="ok")
metrics.observe("mp:request_latency_seconds", duration, modality=modality)
```

- 新指标登记到 `docs/standards/METRICS.md`。
- 标签只放低基数维度（modality/provider/status/reason/model）。

## 4. 链路

- 入口中间件自动处理 `request_id`、`trace_id`（W3C `traceparent`）、`locator`。
- 响应头：`X-Request-Id`、`X-Trace-Id`、`X-ModelPort-Locator`。
- 同一请求所有日志共享三者。

## 5. 提交前验收

```bash
uv run python tests/test_observability.py   # -> observability protocol OK
uv run python scripts/check_rules.py        # -> OK
```

## 6. 代码规则

- 类/函数禁止以 `_` 开头；禁止相对导入（`from .` / `from ..`）。
- 见 `docs/rules/CODE_RULES.md`。