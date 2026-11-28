# 日志规范

> 目标：**结构化、可检索、可定位**。禁止随意 `print` / 拼接字符串日志。
> 参考：OpenTelemetry Logs（timestamp/level/trace_id/span_id/body/attributes）、Google Cloud 结构化日志。

## 1. 结构化 JSON（一行一个对象）

所有日志输出到 stdout，单行 JSON：

```json
{
  "timestamp": "2026-11-28T03:18:21.065Z",
  "level": "ERROR",
  "service": "modelport",
  "event": "http.error",
  "message": "http.error",
  "request_id": "req_7b4aa27d",
  "locator": "404-602A95-BERTH_NOT_FOUND",
  "trace_id": "-",
  "source": {"file": ".../middleware.py", "line": 45, "function": "buildErrorResponse"},
  "error": {"reason": "BERTH_NOT_FOUND", "code": "404-602A95-BERTH_NOT_FOUND", "retryable": false},
  "http": {"method": "GET", "path": "/v1/berths/nope", "status": 404}
}
```

## 2. 必填字段

| 字段 | 说明 |
|---|---|
| `timestamp` | ISO 8601 UTC，毫秒 |
| `level` | `DEBUG` / `INFO` / `WARN` / `ERROR` / `FATAL` |
| `service` | 固定 `modelport` |
| `event` | 事件名（英文、点分），如 `http.access`、`berth.dock` |
| `message` | 简短说明 |
| `request_id` | 请求链路 ID |
| `locator` | 定位码（与响应头/错误体一致） |
| `trace_id` | W3C trace id（读 `traceparent`，缺失自动生成） |
| `source` | `file` / `line` / `function`，用于精准定位代码 |

可选：`attrs`（结构化上下文）、`error`、`http`、`exception`。

## 3. 日志级别

| 级别 | 用途 | 示例 |
|---|---|---|
| `DEBUG` | 详细内部细节，仅开发 | 变量值、分步过程 |
| `INFO` | 生命周期/关键状态变更 | 启动、进港、离港、访问日志 |
| `WARN` | 可恢复异常 | 重试、降级、模型加载慢 |
| `ERROR` | 请求/操作失败 | 带 `error.reason` 与 `locator` |
| `FATAL` | 不可恢复，进程退出 | 配置错误、端口占用 |

## 4. 事件命名

- 点分小写：`http.access`、`http.error`、`berth.dock`、`berth.depart`、`inference.invoke`、`job.create`。
- 事件名稳定，不随消息变化；动态信息放 `attrs`。

## 5. 强制规则

1. **禁止 `print`**，统一用 `mp_kernel.logging.getLogger(name)`。
2. **禁止字符串拼接**日志；用结构化字段。
3. 每条请求内日志必须带同一 `request_id` 与 `locator`。
4. **脱敏**：不记录密码、token、密钥、完整请求体；必要时只记长度/哈希。
5. `ERROR` 必须带 `error.reason`；异常用 `exc_info` 记录堆栈。
6. 高并发 `DEBUG` 需采样，避免日志风暴。
7. 消息使用简洁英文或中文均可，但 `event` 必须英文稳定。

## 6. 代码用法

```python
from mp_kernel.logging import getLogger

logger = getLogger("berth")

logger.info("berth.dock", extra={
    "event": "berth.dock",
    "attrs": {"berthId": spec.id, "provider": spec.provider},
})
```

异常：

```python
logger.error("http.error", extra={
    "event": "http.error",
    "error": {"reason": exc.reason, "code": locator, "retryable": exc.spec.retryable},
    "http": {"method": request.method, "path": request.url.path, "status": exc.httpStatus},
}, exc_info=exc)
```

## 7. 与 OpenTelemetry 的关系

- `timestamp` / `level` / `message` / `attributes` 对应 OTel LogRecord 字段。
- `trace_id` 对应 OTel `TraceId`；后续接入 OTel SDK 可自动关联。
- 当前 `trace_id` 默认 `-`，接入链路追踪后自动填充。

## 9. 访问日志模式

`mp serve --access-log <mode>`：

| 模式 | 行为 | 适用 |
|---|---|---|
| `json`（默认） | 输出结构化 `http.access`（含 request_id/locator/duration） | 生产、可检索 |
| `native` | 使用 uvicorn 原生文本访问日志 | 本地开发、习惯原生格式 |
| `off` | 关闭访问日志 | 只需错误日志 |

> 不建议同时开启两种：会重复记录同一次请求，且原生格式无 `request_id/locator`，无法与错误定位码关联。
> 需要关联定位时请用 `json` 模式。

```bash
# 按定位码
grep '404-602A95-BERTH_NOT_FOUND' app.log

# 按请求
grep 'req_7b4aa27d' app.log

# 只看错误
grep '"level": "ERROR"' app.log
```

## 10. 大模型推理字段（gen_ai）

推理相关日志使用 OpenTelemetry GenAI 语义约定字段（放在 `gen_ai` 对象）：

| 字段 | 含义 |
|---|---|
| `gen_ai.system` | 系统名（`modelport`） |
| `gen_ai.operation.name` | 操作（`synthesize` / `invoke` / `chat`） |
| `gen_ai.request.model` | 模型/泊位 ID |
| `gen_ai.usage.input_tokens` | 输入 token 数 |
| `gen_ai.usage.output_tokens` | 输出 token 数 |
| `gen_ai.response.id` | 响应 ID |
| `gen_ai.response.finish_reasons` | 结束原因 |
| `gen_ai.latency.time_to_first_token` | 首 token 延迟 |
| `gen_ai.latency.time_per_output_token` | 每输出 token 延迟 |

示例：

```json
{
  "event": "inference.invoke",
  "attrs": {"model": "tts-1", "modality": "tts", "duration_ms": 12.3},
  "gen_ai": {"gen_ai.system": "modelport", "gen_ai.operation.name": "synthesize", "gen_ai.request.model": "tts-1", "gen_ai.usage.input_tokens": 5}
}
```

## 11. 与 vLLM / OTel 对齐

- **格式**：`--log-format json`（默认，结构化）或 `text`（vLLM 风格 `LEVEL MM-DD HH:MM:SS [file:line] message`）。
- **指标**：`/metrics` 使用 Prometheus 文本格式，前缀 `mp:`（对应 vLLM 的 `vllm:`），含延迟/Token/请求数直方图与计数，见 `docs/standards/METRICS.md`。
- **追踪**：`trace_id` 已启用——优先读取 W3C `traceparent` 头，缺失则自动生成 32 位十六进制；响应头 `X-Trace-Id` 回传，日志 `trace_id` 与之一致，可直接用 trace 串联跨服务调用。
- **级别**：`--log-level DEBUG|INFO|WARN|ERROR|FATAL`（默认 INFO）。