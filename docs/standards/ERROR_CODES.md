# 错误码与错误响应规范

> 目标：**一个错误一个唯一原因码**，响应自带「定位码」，日志可用同一定位码精准检索。
> 参考：Google AIP-193（`ErrorInfo`: reason/domain/metadata）、RFC 9457（Problem Details）。

## 1. 定位码格式

```text
{httpStatus}-{random6}-{REASON}
```

示例：`404-602A95-BERTH_NOT_FOUND`

| 段 | 含义 |
|---|---|
| `httpStatus` | 200 成功 / 4xx 客户端错误 / 5xx 服务端错误 |
| `random6` | 6 位大写十六进制，每次出现唯一（用于日志定位） |
| `REASON` | 稳定的 `UPPER_SNAKE_CASE` 原因码（机器可读主键） |

- **稳定原因码** `REASON`：用于程序判断，不随出现次数变化。
- **定位码** 整体：用于人和日志检索，一次出现一个。
- 同一请求的响应头 `X-ModelPort-Locator`、日志 `locator`、响应体 `error.code` 三者一致。

## 2. 统一错误响应

```json
{
  "error": {
    "code": "404-602A95-BERTH_NOT_FOUND",
    "httpStatus": 404,
    "reason": "BERTH_NOT_FOUND",
    "domain": "modelport",
    "title": "Berth not found",
    "detail": "berth 'nope' does not exist",
    "instance": "req_7b4aa27d",
    "retryable": false,
    "metadata": { "berthId": "nope" },
    "help": "https://docs.modelport.io/errors/BERTH_NOT_FOUND"
  }
}
```

| 字段 | 说明 |
|---|---|
| `code` | 定位码（状态-随机-原因） |
| `httpStatus` | HTTP 状态码 |
| `reason` | 稳定原因码 |
| `domain` | 错误域，固定 `modelport` |
| `title` | 简短人类可读标题 |
| `detail` | 本次具体说明（可含动态信息） |
| `instance` | 请求 ID（`X-Request-Id`） |
| `retryable` | 是否可重试 |
| `metadata` | 结构化上下文（不含敏感信息） |
| `help` | 帮助文档链接 |

成功响应同样返回 `X-ModelPort-Locator: 200-XXXXXX-OK` 与 `X-Request-Id`。

## 3. 错误码目录

### 通用

| reason | HTTP | retryable | 含义 |
|---|---|---|---|
| `INVALID_REQUEST` | 400 | 否 | 参数缺失/格式错误 |
| `UNSUPPORTED_PARAMETER` | 400 | 否 | 不支持的参数 |
| `UNAUTHORIZED` | 401 | 否 | 未认证 |
| `FORBIDDEN` | 403 | 否 | 无权限 |
| `NOT_FOUND` | 404 | 否 | 资源不存在 |
| `CONFLICT` | 409 | 否 | 冲突 |
| `VALIDATION_ERROR` | 422 | 否 | Schema 校验失败 |
| `RATE_LIMITED` | 429 | 是 | 限流 |
| `INTERNAL_ERROR` | 500 | 否 | 内部错误 |
| `UPSTREAM_TIMEOUT` | 504 | 是 | 上游超时 |

### 泊位 Berth

| reason | HTTP | retryable | 含义 |
|---|---|---|---|
| `BERTH_NOT_FOUND` | 404 | 否 | 泊位不存在 |
| `BERTH_EXISTS` | 409 | 否 | 泊位已存在 |
| `PROVIDER_UNKNOWN` | 400 | 否 | Provider 未注册 |
| `BERTH_LOAD_FAILED` | 503 | 是 | 泊位加载失败 |

### 模型 Model

| reason | HTTP | retryable | 含义 |
|---|---|---|---|
| `MODEL_NOT_FOUND` | 404 | 否 | 模型不存在 |
| `NO_AVAILABLE_BERTH` | 503 | 是 | 无可用泊位 |
| `MODEL_LOADING` | 503 | 是 | 模型加载中 |
| `INFERENCE_FAILED` | 500 | 否 | 推理失败 |

### 协议 / 任务

| reason | HTTP | retryable | 含义 |
|---|---|---|---|
| `PROTOCOL_UNSUPPORTED` | 400 | 否 | 协议不支持 |
| `ENGINE_UNSUPPORTED` | 400 | 否 | 推理引擎不支持 |
| `STREAM_FAILED` | 500 | 否 | 流式失败 |
| `JOB_NOT_FOUND` | 404 | 否 | 任务不存在 |
| `JOB_FAILED` | 500 | 否 | 任务失败 |

## 4. 新增错误码

1. 在 `packages/mp-kernel/src/mp_kernel/errors.py` 的 `ERROR_CATALOG` 增加 `ErrorSpec`。
2. 业务代码 `raise ModelPortError("REASON", detail=..., metadata={...})`。
3. 在本文档登记。
4. 禁止用 `HTTPException` 直接返回（统一走 `ModelPortError`）。

## 5. 与标准的关系

- `reason` ≈ Google AIP-193 `ErrorInfo.reason`（`UPPER_SNAKE_CASE`）。
- `domain` ≈ AIP-193 `ErrorInfo.domain`。
- `metadata` ≈ AIP-193 `ErrorInfo.metadata`。
- 整体 JSON 可参考 RFC 9457 Problem Details（`type/title/detail/instance` + 扩展字段）。

## 6. 日志关联

每条错误日志都带同一个 `locator` 与 `request_id`：

```bash
# 用定位码精确检索
grep '404-602A95-BERTH_NOT_FOUND' app.log
```

详见 `docs/standards/LOGGING.md`。