# 指定推理引擎

> 引擎不是插件。插件是 **Provider**，引擎是 Provider 内部选择的 **Runtime 后端**，通过 `engine` 配置指定。

## 1. 关系

```text
mp dock --provider onnx-demo --engine onnxruntime --model-path /data/m.onnx
                                   │             │
                              Provider 插件    推理引擎
```

- `--provider`：选择能力适配插件（`onnx-demo`、`echo-tts`、`mp-llm-vllm`…）。
- `--engine`：插件内部用哪个推理引擎加载模型。
- `--model-path`：模型文件/目录路径。

## 2. 指定方式

### CLI

```bash
mp dock --id mnist-1 --modality demo --provider onnx-demo \
  --engine onnxruntime --model-path /data/models/mnist-12.onnx
```

### API

```json
{
  "id": "mnist-1",
  "modality": "demo",
  "provider": "onnx-demo",
  "engine": "onnxruntime",
  "model_path": "/data/models/mnist-12.onnx"
}
```

### 配置文件（等价）

```json
{"id":"mnist-1","modality":"demo","provider":"onnx-demo",
 "config":{"engine":"onnxruntime","model_path":"/data/models/mnist-12.onnx"}}
```

## 3. 当前可用引擎

| Provider | engine | 说明 |
|---|---|---|
| `onnx-demo` | `onnxruntime` | ONNX Runtime CPU（示例，已实现） |
| `echo-tts` | — | 假后端，无需引擎 |

## 4. 新增引擎（以 vLLM 为例）

1. 在 `packages/mp-runtime/src/mp_runtime/vllm.py` 实现 `VllmWorker(RuntimeWorker)`。
2. Provider 读取 `self.spec.config.get("engine", "vllm")`，按引擎创建 worker。
3. 不支持的引擎抛 `ModelPortError("ENGINE_UNSUPPORTED", ...)`。

```python
engine = self.spec.config.get("engine", "vllm")
if engine != "vllm":
    raise ModelPortError("ENGINE_UNSUPPORTED", detail=f"unsupported: {engine}")
```

## 5. 错误

```json
{"error":{"code":"400-XXXXXX-ENGINE_UNSUPPORTED","reason":"ENGINE_UNSUPPORTED","detail":"unsupported engine: foo","metadata":{"engine":"foo","supported":["onnxruntime"]}}}
```

## 6. 优先级

`--engine` / `engine` 字段 > `config.engine` > Provider 默认引擎。