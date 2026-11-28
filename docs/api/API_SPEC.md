# ModelPort API 设计规范

> 版本：v1（设计稿）｜状态：待评审后实现。
> 目标：一套协议覆盖 TTS / SoM / ASR / LLM / Image / Video，切换模型不改调用代码。

## 1. 设计原则

1. **版本化**：所有业务接口在 `/v1` 下，破坏性变更升 `/v2`。
2. **资源导向**：泊位（Berth）是一等资源；调用面向「泊位」或「模态」。
3. **OpenAI 兼容优先**：LLM/TTS/ASR/Image 尽量对齐 OpenAI 协议，降低接入成本。
4. **协议统一**：统一错误结构、统一请求 ID、统一分页与异步任务模型。
5. **同步 + 异步 + 流式**：短任务同步返回；长任务（Image/Video）返回 job；LLM/TTS 支持流式。
6. **契约先行**：先定本规范，再实现网关；provider 只实现 `invoke`。

## 2. 通用约定

| 项 | 约定 |
|---|---|
| Base URL | `http://<host>:30522` |
| API 版本 | `/v1` |
| 认证 | `Authorization: Bearer <token>`（可选，默认关闭） |
| 请求体 | `application/json`（音频上传用 `multipart/form-data`） |
| 响应体 | `application/json`；音频/视频/图片为二进制流 |
| 请求追踪 | 请求头 `X-Request-Id`，响应头回传；无则服务端生成 |
| 时间 | ISO 8601 UTC |
| 幂等 | `POST /v1/berths` 用 `id` 幂等，重复返回 409 |

### 2.1 统一错误结构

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

定位码格式：`{httpStatus}-{random6}-{REASON}`，响应头 `X-ModelPort-Locator` 与日志 `locator` 一致。

### 2.2 错误码

完整目录见 [`docs/standards/ERROR_CODES.md`](../standards/ERROR_CODES.md)。常用：

| HTTP | reason | 含义 |
|---|---|---|
| 400 | `INVALID_REQUEST` / `PROVIDER_UNKNOWN` | 参数错误 / Provider 未注册 |
| 401 | `UNAUTHORIZED` | 未认证 |
| 403 | `FORBIDDEN` | 无权限 |
| 404 | `NOT_FOUND` / `BERTH_NOT_FOUND` / `MODEL_NOT_FOUND` | 资源不存在 |
| 409 | `CONFLICT` / `BERTH_EXISTS` | 冲突 / 泊位已存在 |
| 422 | `VALIDATION_ERROR` | Schema 校验失败 |
| 429 | `RATE_LIMITED` | 限流 |
| 503 | `NO_AVAILABLE_BERTH` / `MODEL_LOADING` | 无可用泊位 / 加载中 |
| 500 | `INTERNAL_ERROR` / `INFERENCE_FAILED` | 内部 / 推理错误 |
| 504 | `UPSTREAM_TIMEOUT` | 上游超时 |

## 3. 资源模型

### 3.1 Berth（泊位）

```json
{
  "id": "tts-1",
  "modality": "tts",
  "provider": "echo-tts",
  "version": "latest",
  "status": "docked",
  "created_at": "2026-11-28T02:00:00Z",
  "meta": { "gpu": 0 }
}
```

`status`：`loading` | `docked` | `unloading` | `departed` | `error`。

### 3.2 ModelSpec（进港请求）

```json
{
  "id": "tts-1",
  "modality": "tts",
  "provider": "echo-tts",
  "version": "latest",
  "config": { "voice": "default" }
}
```

### 3.3 Job（异步任务）

```json
{
  "id": "job_123",
  "berth_id": "video-1",
  "status": "queued",
  "result": null,
  "error": null,
  "created_at": "2026-11-28T02:00:00Z"
}
```

`status`：`queued` | `running` | `succeeded` | `failed`。

## 4. 管理接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/health` | 平台健康 |
| GET | `/v1/catalog` | 可用 provider/模态目录 |
| GET | `/v1/berths` | 泊位列表（分页） |
| POST | `/v1/berths` | 进港（创建泊位） |
| GET | `/v1/berths/{id}` | 泊位详情 |
| DELETE | `/v1/berths/{id}` | 离港 |
| GET | `/v1/berths/{id}/health` | 泊位健康 |
| POST | `/v1/berths/{id}/invoke` | 通用调用（透传 payload） |

### 4.1 进港

```http
POST /v1/berths
Content-Type: application/json

{ "id": "tts-1", "modality": "tts", "provider": "echo-tts", "config": {} }
```

响应 `201`：

```json
{ "id": "tts-1", "status": "docked" }
```

### 4.2 通用调用

```http
POST /v1/berths/tts-1/invoke
Content-Type: application/json

{ "text": "hello" }
```

响应 `200`：provider 自定义结果（透传）。

## 5. 模态调用接口（OpenAI 兼容）

| 模态 | 方法/路径 | 说明 |
|---|---|---|
| LLM | `POST /v1/chat/completions` | 对话补全，支持 `stream` |
| TTS | `POST /v1/audio/speech` | 返回音频二进制 |
| ASR | `POST /v1/audio/transcriptions` | `multipart/form-data` |
| Image | `POST /v1/images/generations` | 支持异步 job |
| Video | `POST /v1/videos/generations` | 异步 job |
| SoM | `POST /v1/som/decide` | 决策模型：状态/上下文 → 决策 |

### 5.1 LLM

```http
POST /v1/chat/completions
{ "model": "llm-1", "messages": [{"role":"user","content":"hi"}] }
```

```json
{
  "id": "chatcmpl_1",
  "object": "chat.completion",
  "model": "llm-1",
  "choices": [{"index":0,"message":{"role":"assistant","content":"..."},"finish_reason":"stop"}],
  "usage": {"prompt_tokens":1,"completion_tokens":2,"total_tokens":3}
}
```

`stream: true` → `text/event-stream`，逐块 `data: {...}`，结束 `data: [DONE]`。

### 5.2 TTS

```http
POST /v1/audio/speech
{ "model": "tts-1", "input": "hello", "voice": "default" }
```

响应：`Content-Type: audio/wav`，二进制音频。

### 5.3 ASR

```http
POST /v1/audio/transcriptions   (multipart/form-data: file=@a.wav, model=tts-1)
```

```json
{ "text": "hello world", "segments": [] }
```

### 5.4 Image

```http
POST /v1/images/generations
{ "model": "img-1", "prompt": "a cat", "n": 1, "size": "1024x1024" }
```

同步返回 `200 { "data": [{"url": "..."}] }`；`async=true` 返回 `202 { "job_id": "..." }`。

### 5.5 Video

```http
POST /v1/videos/generations
{ "model": "vid-1", "prompt": "a river", "frames": 64, "fps": 8 }
```

返回 `202 { "job_id": "..." }`。

### 5.6 SoM（决策模型）

```http
POST /v1/som/decide
{ "model": "som-1", "state": {"score": 3}, "options": [{"id":"a"},{"id":"b"}] }
```

```json
{ "decision": "a", "score": 0.92, "explanation": "..." }
```

## 6. 异步任务

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/jobs/{id}` | 查询任务 |
| GET | `/v1/jobs/{id}/events` | SSE 进度流 |
| DELETE | `/v1/jobs/{id}` | 取消任务 |

## 7. 分页与过滤

列表接口支持 `?limit=20&cursor=<id>&modality=tts&status=docked`。

响应：

```json
{ "items": [ ... ], "next_cursor": "tts-2" }
```

## 8. 与当前实现的差异（待对齐）

| 设计 | 当前实现 | 动作 |
|---|---|---|
| `POST /v1/berths/{id}/invoke` | `POST /v1/models/{id}/invoke` | 重命名为 berths |
| 统一错误结构 | FastAPI 默认 `detail` | 增加异常处理器 |
| `/v1/catalog` | 无 | 新增 |
| `GET /v1/berths/{id}` | 无 | 新增 |
| 模态专用路由 | 仅 `/v1/tts/synthesize` | 逐步补齐 |
| 异步 job | 无 | 新增 |
| 认证/限流 | 无 | 平台插件 |

## 9. 建议实现顺序

1. 统一错误结构与请求 ID（网关中间件）。
2. 重命名通用调用为 `/v1/berths/{id}/invoke`，补 `GET /v1/berths/{id}`。
3. `/v1/catalog` + `/v1/providers`。
4. 模态路由：先 TTS，再 ASR/LLM/Image/Video/SoM。
5. 异步 job 与 SSE。
6. 认证、限流、指标（平台插件）。

## 10. 多协议 LLM 入口

同一后端能力对外暴露三种协议，详见 [`PROTOCOLS.md`](./PROTOCOLS.md)：

| 协议 | 入口 | 认证头 |
|---|---|---|
| OpenAI Chat Completions | `POST /v1/chat/completions` | `Authorization: Bearer` |
| OpenAI Responses（最新） | `POST /v1/responses` | `Authorization: Bearer` |
| Anthropic Messages | `POST /v1/messages` | `x-api-key` + `anthropic-version` |

三者统一转换为内部 `LLMRequest`，由调度层分发到泊位，不重复部署模型。

## 11. SoM 说明

`som` 指 **决策模型（Decision Model）**：输入状态/上下文（可选候选动作），输出决策、评分与解释。

```json
// 请求
{ "state": {...}, "context": {...}, "options": [...], "constraints": {...} }
// 响应
{ "decision": ..., "score": 0.0, "explanation": "...", "metadata": {...} }
```

契约见 `packages/mp-seams/src/mp_seams/som.py`（`SomProvider.decide`）。

## 12. 后端接口

按功能域划分的路由与契约见 [`BACKEND_DESIGN.md`](./BACKEND_DESIGN.md)。