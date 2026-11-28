# 生产多模型日志示例与排查

> 场景：生产部署 3 个泊位（`tts-1`、`tts-2`、`mnist-1`），同时对外服务。
> 日志事件：**访问审计 / 推理追踪 / 生命周期 / 错误定位**，全部结构化 JSON。

## 1. 事件类型

| event | 级别 | 作用 |
|---|---|---|
| `http.access` | INFO | 每个请求的审计（方法/路径/状态/耗时/定位码） |
| `inference.invoke` | INFO | 推理追踪（模型/模态/耗时/token） |
| `berth.dock` | INFO | 进港（模型加载耗时） |
| `berth.depart` | INFO | 离港 |
| `http.error` | ERROR | 错误定位（原因码/定位码/堆栈） |

## 2. 真实样例

### 2.1 进港（多模型）

```json
{"event":"berth.dock","request_id":"req_8792e561","locator":"200-C7C5BF-OK","attrs":{"berthId":"tts-1","modality":"tts","provider":"echo-tts","version":"latest","load_duration_ms":1.2}}
{"event":"berth.dock","request_id":"req_9776b28e","attrs":{"berthId":"tts-2","modality":"tts","provider":"echo-tts","load_duration_ms":0.8}}
{"event":"berth.dock","request_id":"req_39f2c4ed","attrs":{"berthId":"mnist-1","modality":"demo","provider":"onnx-demo","load_duration_ms":5.2}}
```

### 2.2 推理（区分模型）

```json
{"event":"inference.invoke","request_id":"req_26ce6bf6","source":{"file":".../gateway.py","line":138,"function":"tts_synthesize"},"attrs":{"model":"tts-1","modality":"tts","provider":"echo-tts","duration_ms":0.02},"gen_ai":{"gen_ai.system":"modelport","gen_ai.operation.name":"synthesize","gen_ai.request.model":"tts-1","gen_ai.usage.input_tokens":10}}
{"event":"inference.invoke","request_id":"req_d797c7a4","attrs":{"model":"mnist-1","modality":"demo","provider":"onnx-demo","duration_ms":5.26},"gen_ai":{"gen_ai.operation.name":"invoke","gen_ai.request.model":"mnist-1"}}
```

### 2.3 访问审计

```json
{"event":"http.access","request_id":"req_26ce6bf6","locator":"200-4987CC-OK","http":{"method":"POST","path":"/v1/tts/synthesize","status":200,"duration_ms":0.99}}
```

### 2.4 错误定位

```json
{"level":"ERROR","event":"http.error","request_id":"req_43b7bd95","locator":"409-6FCF1B-BERTH_EXISTS","error":{"reason":"BERTH_EXISTS","code":"409-6FCF1B-BERTH_EXISTS","retryable":false},"attrs":{"detail":"berth already exists: tts-1","metadata":{"berthId":"tts-1"}},"http":{"method":"POST","path":"/v1/berths","status":409}}
{"level":"ERROR","event":"http.error","request_id":"req_04aa08f4","locator":"503-BB3D42-NO_AVAILABLE_BERTH","error":{"reason":"NO_AVAILABLE_BERTH","retryable":true},"attrs":{"detail":"no tts berth available","metadata":{"modality":"tts"}},"http":{"path":"/v1/tts/synthesize","status":503}}
```

## 3. 生产排查流程

```bash
# 1. 客户端拿到定位码/请求 ID
X-ModelPort-Locator: 503-BB3D42-NO_AVAILABLE_BERTH
X-Request-Id: req_04aa08f4

# 2. 用定位码或请求 ID 精确检索
grep '503-BB3D42-NO_AVAILABLE_BERTH' app.log
grep 'req_04aa08f4' app.log

# 3. 看同一请求的推理日志与 source 代码行
# 4. 看 /metrics 确认是否整体过载
curl -s localhost:30522/metrics | grep 'mp:num_requests_waiting\|mp:request_errors_total'
```

## 4. 多模型区分维度

| 维度 | 字段 |
|---|---|
| 哪个模型 | `attrs.model` / `gen_ai.gen_ai.request.model` |
| 哪类模态 | `attrs.modality` |
| 哪个后端 | `attrs.provider` |
| 哪个请求 | `request_id` |
| 哪次出现 | `locator` |
| 代码位置 | `source.file/line/function` |

## 5. 与指标联动

- 错误日志 `error.reason` ↔ `mp:request_errors_total{reason=...}`
- 推理日志 `attrs.duration_ms` ↔ `mp:request_latency_seconds`
- 模型维度 ↔ `mp:request_total{modality,provider}`

详见 `docs/standards/METRICS.md`。