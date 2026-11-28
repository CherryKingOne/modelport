# ModelPort 多协议支持设计

> 目标：同一套后端能力，对外同时支持 **OpenAI Chat Completions**、**OpenAI Responses（最新）**、**Anthropic Messages** 三种协议；调用方按自己生态选协议，后端只实现一次。

## 1. 协议总览

| 协议 | 入口 | 说明 |
|---|---|---|
| OpenAI Chat Completions | `POST /v1/chat/completions` | 最广泛兼容 |
| OpenAI Responses（最新） | `POST /v1/responses` | 有状态、内置工具/推理项 |
| Anthropic Messages | `POST /v1/messages` | Claude 生态，`x-api-key` + `anthropic-version` |

三者最终都转换为内部统一请求 `LLMRequest`，再分发到泊位。

## 2. 内部统一模型

```python
@dataclass
class LLMRequest:
    messages: list[ChatMessage]
    system: str | None = None
    max_tokens: int | None = None
    temperature: float = 0.7
    top_p: float | None = None
    stop: list[str] | None = None
    tools: list[dict] | None = None
    stream: bool = False
```

响应统一为：

```python
@dataclass
class LLMResult:
    content: str
    tool_calls: list[dict]
    finish_reason: str
    usage: dict[str, int]
```

## 3. OpenAI Chat Completions

### 请求

```http
POST /v1/chat/completions
Authorization: Bearer <token>
Content-Type: application/json

{
  "model": "llm-1",
  "messages": [
    {"role": "system", "content": "You are helpful."},
    {"role": "user", "content": "你好"}
  ],
  "temperature": 0.7,
  "max_tokens": 512,
  "stream": false
}
```

### 响应

```json
{
  "id": "chatcmpl_1",
  "object": "chat.completion",
  "created": 1700000000,
  "model": "llm-1",
  "choices": [
    {"index": 0, "message": {"role": "assistant", "content": "你好！"}, "finish_reason": "stop"}
  ],
  "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
}
```

### 流式

`stream: true` → `text/event-stream`，逐块：

```text
data: {"choices":[{"delta":{"content":"你"}}]}
data: {"choices":[{"delta":{"content":"好"}}]}
data: [DONE]
```

## 4. OpenAI Responses（最新）

### 请求

```http
POST /v1/responses
Content-Type: application/json

{
  "model": "llm-1",
  "instructions": "You are helpful.",
  "input": "你好",
  "max_output_tokens": 512,
  "stream": false
}
```

`input` 可为字符串，或输入项数组：

```json
{
  "model": "llm-1",
  "input": [
    {"role": "user", "content": [{"type": "input_text", "text": "你好"}]}
  ]
}
```

### 响应

```json
{
  "id": "resp_1",
  "object": "response",
  "created_at": 1700000000,
  "model": "llm-1",
  "status": "completed",
  "output": [
    {
      "type": "message",
      "role": "assistant",
      "content": [{"type": "output_text", "text": "你好！"}]
    }
  ],
  "usage": {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
}
```

### 流式

SSE 带事件类型：

```text
event: response.created
data: {"type":"response.created","response":{...}}

event: response.output_text.delta
data: {"type":"response.output_text.delta","delta":"你"}

event: response.completed
data: {"type":"response.completed","response":{...}}
```

## 5. Anthropic Messages

### 请求

```http
POST /v1/messages
x-api-key: <key>
anthropic-version: 2023-06-01
Content-Type: application/json

{
  "model": "llm-1",
  "max_tokens": 512,
  "system": "You are helpful.",
  "messages": [{"role": "user", "content": "你好"}],
  "stream": false
}
```

> `max_tokens` 为必填。

### 响应

```json
{
  "id": "msg_1",
  "type": "message",
  "role": "assistant",
  "model": "llm-1",
  "content": [{"type": "text", "text": "你好！"}],
  "stop_reason": "end_turn",
  "usage": {"input_tokens": 10, "output_tokens": 5}
}
```

### 流式

SSE 事件序列：

```text
event: message_start
data: {"type":"message_start","message":{...}}

event: content_block_delta
data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"你"}}

event: message_stop
data: {"type":"message_stop"}
```

## 6. 协议转换表

| 内部字段 | OpenAI Chat | OpenAI Responses | Anthropic |
|---|---|---|---|
| messages | `messages` | `input` + `instructions` | `messages` + `system` |
| max_tokens | `max_tokens` | `max_output_tokens` | `max_tokens`（必填） |
| system | `messages[role=system]` | `instructions` | `system` |
| stream | `stream` | `stream` | `stream` |
| 工具 | `tools` | `tools` | `tools` |
| 结束原因 | `finish_reason` | `status` | `stop_reason` |

## 7. 路由与实现建议

- 新增 `packages/mp-protocols/`（或 `plugins/core/mp-protocol-openai` 等）存放适配器：
  - `openai_chat.py`：`to_internal()` / `to_response()`
  - `openai_responses.py`
  - `anthropic.py`
- 网关按路径分发到对应适配器，适配器只做「协议 ↔ 内部模型」转换。
- 流式：适配器把内部增量事件翻译为各协议 SSE 事件。
- 认证：OpenAI 用 `Authorization: Bearer`；Anthropic 用 `x-api-key` + `anthropic-version`。

## 8. 兼容性策略

- 三协议共享同一泊位与调度，不重复部署模型。
- 未支持字段：忽略并返回 `unsupported_parameter` 警告（或 400，按配置）。
- 版本：Anthropic `anthropic-version` 缺失时默认 `2023-06-01`。
- 模型名映射：`model` 字段映射到泊位 `id` 或 catalog 别名。