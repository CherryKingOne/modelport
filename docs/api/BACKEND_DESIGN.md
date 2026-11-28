# ModelPort 后端接口设计（按功能规划）

> 目标：后端按「功能域」拆分接口，每个功能域有清晰的职责、路由前缀、请求/响应与依赖。
> 分层：**协议层 → 调度层 → 泊位层 → 运行时层**，上层不依赖下层实现细节。

## 1. 功能域总览

| 功能域 | 职责 | 路由前缀 |
|---|---|---|
| 目录 Catalog | 可用模型/Provider/别名 | `/v1/catalog`、`/v1/providers` |
| 泊位 Berth | 进港/离港/健康/详情 | `/v1/berths` |
| 调度 Dispatch | 把请求路由到合适泊位 | `/v1/dispatch`、`/v1/models/{id}/invoke` |
| 协议 Protocol | 多协议入口与转换 | `/v1/chat/completions`、`/v1/responses`、`/v1/messages` |
| 任务 Job | 长任务（Image/Video） | `/v1/jobs` |
| 可观测 Observability | 健康/指标/日志 | `/v1/health`、`/metrics` |
| 平台 Platform | 鉴权/配额/限流 | 中间件 |

## 2. 目录 Catalog

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/catalog` | 模型目录（别名、模态、Provider、能力） |
| GET | `/v1/providers` | 已注册 Provider 列表 |
| GET | `/v1/catalog/{model}` | 单个模型详情 |

响应示例：

```json
{
  "items": [
    {
      "model": "tts-1",
      "modality": "tts",
      "provider": "echo-tts",
      "aliases": ["tts-default"],
      "capabilities": ["synthesize"]
    }
  ]
}
```

## 3. 泊位 Berth

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/berths` | 列表（分页/过滤） |
| POST | `/v1/berths` | 进港（创建） |
| GET | `/v1/berths/{id}` | 详情 |
| DELETE | `/v1/berths/{id}` | 离港 |
| GET | `/v1/berths/{id}/health` | 泊位健康 |
| POST | `/v1/berths/{id}/invoke` | 通用调用（透传） |

进港请求：

```json
{ "id": "tts-1", "modality": "tts", "provider": "echo-tts", "version": "latest", "config": {} }
```

## 4. 调度 Dispatch

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/v1/dispatch` | 按 `model`/`modality` 选泊位并调用 |
| POST | `/v1/models/{id}/invoke` | 指定泊位调用（内部/调试） |

调度请求：

```json
{ "model": "tts-1", "payload": { "text": "hello" } }
```

调度规则（建议顺序）：
1. 显式 `berth_id`；
2. `model` 别名 → 泊位；
3. 同模态健康泊位轮询/最少负载；
4. 无可用 → `503 no_available_berth`。

## 5. 协议 Protocol

| 方法 | 路径 | 协议 |
|---|---|---|
| POST | `/v1/chat/completions` | OpenAI Chat |
| POST | `/v1/responses` | OpenAI Responses |
| POST | `/v1/messages` | Anthropic Messages |

详见 `docs/api/PROTOCOLS.md`。协议层只做转换，不直接操作运行时。

## 6. 任务 Job（长任务）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/v1/jobs` | 创建任务 |
| GET | `/v1/jobs/{id}` | 查询 |
| GET | `/v1/jobs/{id}/events` | SSE 进度 |
| DELETE | `/v1/jobs/{id}` | 取消 |

## 7. 可观测 Observability

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/v1/health` | 平台健康 |
| GET | `/metrics` | Prometheus 指标 |
| GET | `/v1/berths/{id}/health` | 泊位健康 |

## 8. 平台 Platform（中间件）

| 能力 | 作用点 | 说明 |
|---|---|---|
| 认证 Auth | 全局 | Bearer / x-api-key |
| 配额 Quota | 全局 | 租户/模型级 |
| 限流 RateLimit | 全局 | 令牌桶 |
| 日志 Logging | 全局 | 结构化 + request_id |

## 9. 调用链

```text
Client
  │  (OpenAI Chat / Responses / Anthropic)
  ▼
Protocol Layer  ── 转换为 LLMRequest
  ▼
Dispatch Layer  ── 选泊位 / 负载均衡
  ▼
Berth Layer     ── 生命周期 / 健康
  ▼
Provider        ── 适配
  ▼
Runtime Worker  ── 真实推理
```

## 10. 内部服务契约（进程内）

| 服务名 | 提供方 | 关键方法 |
|---|---|---|
| `catalog` | Catalog 插件 | `list()`, `resolve(model)` |
| `berth` | Berth 插件 | `dock()`, `depart()`, `list()`, `find_by_modality()` |
| `dispatch` | Dispatch 插件 | `dispatch(model, payload)` |
| `route` | Route 插件 | FastAPI app |
| `jobs` | Job 插件 | `create()`, `get()`, `cancel()` |
| `auth` | Platform 插件 | `verify(headers)` |

## 11. 错误与超时

| 场景 | 错误码 |
|---|---|
| 模型不存在 | 404 `model_not_found` |
| 无可用泊位 | 503 `no_available_berth` |
| 模型加载中 | 503 `model_loading` |
| 上游超时 | 504 `upstream_timeout` |
| 协议字段不支持 | 400 `unsupported_parameter` |

## 12. 实施顺序

1. Catalog + Berth 详情（管理面）。
2. Dispatch（统一选泊位）。
3. Protocol 适配（先 OpenAI Chat，再 Responses、Anthropic）。
4. Job（Image/Video 异步）。
5. Platform（Auth/Quota/限流/指标）。