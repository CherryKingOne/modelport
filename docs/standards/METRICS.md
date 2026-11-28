# 指标规范（Prometheus）

> 对齐 vLLM 的 `/metrics` 实践：Prometheus 文本格式，`mp:` 前缀（vLLM 用 `vllm:`）。
> 端点：`GET /metrics`。

## 1. 指标清单

| 指标 | 类型 | 标签 | 说明 |
|---|---|---|---|
| `mp:request_total` | Counter | `modality,provider,status` | 请求总数 |
| `mp:request_errors_total` | Counter | `reason` | 错误数（按原因码） |
| `mp:request_latency_seconds` | Histogram | `modality` | 端到端延迟 |
| `mp:time_to_first_token_seconds` | Histogram | `modality` | 首 token 延迟（LLM） |
| `mp:inter_token_latency_seconds` | Histogram | `modality` | token 间延迟（LLM） |
| `mp:prompt_tokens_total` | Counter | `model` | 输入 token |
| `mp:generation_tokens_total` | Counter | `model` | 输出 token |
| `mp:num_requests_running` | Gauge | `model` | 运行中请求 |
| `mp:num_requests_waiting` | Gauge | `model` | 排队请求 |

## 2. 输出示例

```text
# TYPE mp:request_total counter
mp:request_total{modality="tts",provider="echo-tts",status="ok"} 1
# TYPE mp:request_latency_seconds histogram
mp:request_latency_seconds_bucket{modality="tts"}le="0.1",1
mp:request_latency_seconds_sum{modality="tts"} 0.012
mp:request_latency_seconds_count{modality="tts"} 1
```

## 3. 与 vLLM 对应

| ModelPort | vLLM |
|---|---|
| `mp:request_total` | `vllm:request_success` |
| `mp:request_latency_seconds` | `vllm:e2e_request_latency_seconds` |
| `mp:time_to_first_token_seconds` | `vllm:time_to_first_token_seconds` |
| `mp:inter_token_latency_seconds` | `vllm:inter_token_latency_seconds` |
| `mp:prompt_tokens_total` | `vllm:prompt_tokens` |
| `mp:generation_tokens_total` | `vllm:generation_tokens` |
| `mp:num_requests_running` | `vllm:num_requests_running` |
| `mp:num_requests_waiting` | `vllm:num_requests_waiting` |

## 4. 约定

- 名称：`mp:<subject>_<unit>_total` / `_seconds`。
- 标签只放低基数维度（modality/provider/status/reason/model）。
- 直方图默认桶：`0.01,0.05,0.1,0.25,0.5,1,2.5,5,10,30,60` 秒。
- 不要为每个请求生成唯一标签（高基数会拖垮 Prometheus）。