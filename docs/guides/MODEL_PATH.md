# 自定义模型路径（用户自备模型）

> 用户自己下载好模型，通过 `--model-path` 或 API `model_path` 指定路径加载，无需把模型放进仓库。

## 1. 路径解析规则

`resolveModelPath()`（`packages/mp-runtime/src/mp_runtime/base.py`）：

1. `~` 展开为用户目录；
2. 绝对路径直接使用；
3. 相对路径基于 `modelsDir` 或环境变量 `MP_MODELS_DIR`（默认 `models/`）。

```python
from mp_runtime.base import resolveModelPath

resolveModelPath("~/models/mnist-12.onnx")
resolveModelPath("mnist-12.onnx")                 # -> <cwd>/models/mnist-12.onnx
resolveModelPath("mnist-12.onnx", "/data/models") # -> /data/models/mnist-12.onnx
```

## 2. CLI

> 相对路径由**服务端**解析：启动 `mp serve` 时设置 `MP_MODELS_DIR`，客户端只传路径字符串。

```bash
# 绝对路径
mp dock --id mnist-1 --modality demo --provider onnx-demo \
  --model-path /data/models/mnist-12.onnx

# 相对路径（服务端 MP_MODELS_DIR 或 models/）
MP_MODELS_DIR=/data/models mp serve --profile profiles/demo.yml &
mp dock --id mnist-1 --modality demo --provider onnx-demo --model-path mnist-12.onnx
```

## 3. API

```bash
curl -X POST localhost:8000/v1/berths -H 'Content-Type: application/json' \
  -d '{"id":"mnist-1","modality":"demo","provider":"onnx-demo","model_path":"/data/models/mnist-12.onnx"}'
```

等价写法（放进 config）：

```json
{"id":"mnist-1","modality":"demo","provider":"onnx-demo","config":{"model_path":"/data/models/mnist-12.onnx"}}
```

## 4. Provider 使用

```python
from mp_runtime.base import resolveModelPath

class MyProvider(ModelService):
    async def load(self):
        path = resolveModelPath(self.spec.config["model_path"])
        if not path.exists():
            raise ModelPortError("MODEL_NOT_FOUND", detail=f"not found: {path}")
        # 用 path 加载模型
```

## 5. 错误

路径不存在时返回：

```json
{"error":{"code":"404-XXXXXX-MODEL_NOT_FOUND","reason":"MODEL_NOT_FOUND","detail":"model file not found: /data/models/x.onnx","metadata":{"modelPath":"/data/models/x.onnx"}}}
```

## 6. 建议

- 生产用绝对路径或 `MP_MODELS_DIR` 统一根目录。
- 模型文件不入 git（`.gitignore` 已排除常见权重格式）。
- 路径含空格时用引号包裹。
- 权限不足会在加载时报错，日志 `source` 可定位到 provider 代码行。