# 推理引擎接入指南（引擎不是插件）

> 常见困惑：vLLM / PyTorch / ONNX 这些推理引擎要不要写成插件？
> 答案：**不需要**。引擎被 Runtime Worker 封装，再由 Provider 插件适配成能力。

## 1. 分层

```text
推理引擎 (vLLM / PyTorch / ONNX Runtime / 远程服务)
        │  调用
        ▼
Runtime Worker (packages/mp-runtime/mp_runtime/*.py)
        │  统一 load/unload/invoke
        ▼
Provider 插件 (plugins/<modality>/mp-<modality>-<name>/)
        │  把 worker 适配成 Seam 契约
        ▼
Berth 泊位 (mp-berth)  →  Route 网关 (mp-route)
```

| 层 | 职责 | 是否插件 |
|---|---|---|
| 推理引擎 | 真正跑模型（GPU/CPU） | 否，第三方 |
| Runtime Worker | 封装引擎生命周期与推理 | 否，普通类 |
| Provider 插件 | 适配成 `TTSProvider`/`LLMProvider`… | 是 |
| Berth | 进港/离港/健康 | 是（核心插件） |
| Route | 对外 API | 是（核心插件） |

## 2. 为什么引擎不做插件

- 引擎依赖重（CUDA/torch/vllm），插件应保持轻量、可插拔。
- 引擎生命周期需要独立进程/显存管理，不适合塞进通用插件。
- 插件只依赖 Seam 契约，换引擎不改上层。

## 3. 接入 vLLM（LLM 示例）

1. **Runtime Worker**：`packages/mp-runtime/src/mp_runtime/vllm.py`

```python
from mp_runtime.base import RuntimeWorker

class VllmWorker(RuntimeWorker):
    modality = "llm"

    def load(self):
        # 启动 vLLM 引擎/子进程，加载模型
        self.loaded = True

    def invoke(self, payload):
        # 调用 vLLM 生成，返回统一结构
        return {"content": "...", "finish_reason": "stop", "usage": {}}
```

2. **Provider 插件**：`plugins/llm/mp-llm-vllm/`

```python
from mp_kernel import Plugin
from mp_seams.llm import LLMProvider, LLMRequest, LLMResult

class VllmLLM(LLMProvider):
    async def chat(self, req: LLMRequest) -> LLMResult:
        raw = self.worker.invoke(req.__dict__)
        return LLMResult(**raw)

class VllmProviderPlugin(Plugin):
    name = "mp-llm-vllm"

    def apply(self, ctx, config):
        ctx.get("berth").register_factory(
            "vllm", lambda context, spec: VllmLLM(context, spec)
        )
```

3. **启用**：`profiles/*.yml` 加 `- name: mp-llm-vllm`，`PLUGIN_REGISTRY` 注册。

## 4. 目录对照

| 引擎类型 | Worker | Provider 目录 |
|---|---|---|
| LLM (vLLM) | `mp_runtime/vllm.py` | `plugins/llm/mp-llm-vllm/` |
| TTS (Piper) | `mp_runtime/piper.py` | `plugins/tts/mp-tts-piper/` |
| ASR (Whisper) | `mp_runtime/whisper.py` | `plugins/asr/mp-asr-whisper/` |
| Image (ComfyUI) | `mp_runtime/comfyui.py` | `plugins/image/mp-image-comfyui/` |
| SoM (决策) | `mp_runtime/som.py` | `plugins/som/mp-som-<name>/` |

## 5. 记忆口诀

**引擎跑模型，Worker 管生命周期，Provider 接契约，Berth 管泊位，Route 出 API。**