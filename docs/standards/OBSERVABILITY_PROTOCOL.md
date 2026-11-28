# ModelPort 可观测协议（新代码必须遵循）

> 目的：把「错误码 + 结构化日志 + 指标 + 链路」固化为协议。开发新模型/新插件/新路由时，**直接按本协议实现**，不要各自造轮子。
> 验收：`uv run python tests/test_observability.py` 必须输出 `observability protocol OK`。

## 1. 三件套

| 支柱 | 作用 | 实现位置 |
|---|---|---|
| 错误定位码 | 一次错误一个唯一码，可检索 | `mp_kernel/errors.py` |
| 结构化日志 | 事件化、带 request/trace/locator/source | `mp_kernel/logging.py` |
| Prometheus 指标 | 趋势与过载判断 | `mp_route/metrics.py` |

## 2. 错误定位码

格式：`{httpStatus}-{random6}-{REASON}`，如 `404-A1B2C3-BERTH_NOT_FOUND`。

新代码：

```python
from mp_kernel.errors import ModelPortError

raise ModelPortError(
    "BERTH_NOT_FOUND",
    detail=f"berth '{berth_id}' does not exist",
    metadata={"berthId": berth_id},
)
```

- 原因码必须先登记到 `ERROR_CATALOG`（`errors.py`）并在 `docs/standards/ERROR_CODES.md` 记录。
- 禁止 `raise HTTPException(...)`，统一 `ModelPortError`。

## 3. 结构化日志

```python
from mp_kernel.logging import getLogger

logger = getLogger("berth")

logger.info("berth.dock", extra={
    "event": "berth.dock",
    "attrs": {"berthId": spec.id, "modality": spec.modality, "provider": spec.provider},
})
```

必带字段由 `JsonFormatter` 自动补齐：`timestamp/level/service/event/message/request_id/locator/trace_id/source`。

推理日志额外带 `genAi`（OpenTelemetry GenAI）：

```python
logger.info("inference.invoke", extra={
    "event": "inference.invoke",
    "attrs": {"model": model_id, "modality": modality, "duration_ms": ms},
    "genAi": {
        "gen_ai.system": "modelport",
        "gen_ai.operation.name": "invoke",
        "gen_ai.request.model": model_id,
        "gen_ai.usage.input_tokens": input_tokens,
        "gen_ai.usage.output_tokens": output_tokens,
    },
})
```

禁止 `print`、禁止字符串拼接、必须脱敏。

## 4. 指标

```python
from mp_route.metrics import Metrics

metrics.inc("mp:request_total", 1, modality=modality, provider=provider, status="ok")
metrics.observe("mp:request_latency_seconds", duration, modality=modality)
```

- 名称 `mp:` 前缀；标签只放低基数维度。
- 新指标登记到 `docs/standards/METRICS.md`。

## 5. 链路

- 入口中间件自动生成/透传 `request_id` 与 `trace_id`（W3C `traceparent`）。
- 响应头：`X-Request-Id`、`X-Trace-Id`、`X-ModelPort-Locator`。
- 同一请求所有日志共享三者。

## 6. 新代码验收清单

- [ ] 错误走 `ModelPortError`，原因码已登记
- [ ] 关键事件有结构化日志（event + attrs）
- [ ] 推理有 `gen_ai` 字段
- [ ] 有 `mp:` 指标（请求/延迟/错误）
- [ ] `uv run python tests/test_observability.py` 通过
- [ ] `uv run python scripts/check_rules.py` 通过