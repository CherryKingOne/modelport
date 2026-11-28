---
name: modelport-plugin
description: Use when adding a new model type, provider, or inference engine to ModelPort. Explains the layering (engine -> runtime worker -> provider plugin -> berth -> route) and the exact steps/files to add a plugin without touching the kernel.
---

# ModelPort 插件与推理引擎接入

完整文档：`docs/guides/INFERENCE_ENGINE.md`、`docs/plugins/PLUGIN_PROTOCOL.md`。

## 分层（引擎不是插件）

```text
推理引擎(vLLM/PyTorch/ONNX) -> Runtime Worker(packages/mp-runtime) -> Provider 插件(plugins/<模态>) -> Berth -> Route
```

- **推理引擎**：第三方，真正跑模型，不做插件。
- **Runtime Worker**：`packages/mp-runtime/src/mp_runtime/<engine>.py`，封装 load/unload/invoke。
- **Provider 插件**：`plugins/<modality>/mp-<modality>-<name>/`，把 worker 适配成 Seam（`TTSProvider`/`LLMProvider`/...）。
- **Berth / Route**：核心插件，不用改。

## 新增 TTS 插件步骤

1. 建 `plugins/tts/mp-tts-<name>/pyproject.toml` + `src/mp_tts_<name>/__init__.py`。
2. 实现 `Plugin.apply(ctx, config)`，注册工厂：
   ```python
   from mp_kernel import Plugin

   class XxxProviderPlugin(Plugin):
       name = "mp-tts-xxx"
       def apply(self, ctx, config):
           ctx.get("berth").register_factory(
               "xxx", lambda context, spec: XxxTTS(context, spec)
           )
   ```
3. `apps/mp-cli/src/mp_cli/main.py` 的 `PLUGIN_REGISTRY` 注册：
   `"mp-tts-xxx": ("mp_tts_xxx", "XxxProviderPlugin")`。
4. `profiles/*.yml` 加 `- name: mp-tts-xxx`。
5. 遵守可观测协议（见 `modelport-observability` skill）。
6. 校验：
   ```bash
   uv sync
   uv run python scripts/check_rules.py
   uv run python tests/test_observability.py
   ```

## 目录

| 模态 | Provider 目录 | Seam 方法 |
|---|---|---|
| TTS | `plugins/tts/` | `TTSProvider.synthesize` |
| ASR | `plugins/asr/` | `ASRProvider.transcribe` |
| LLM | `plugins/llm/` | `LLMProvider.chat` |
| Image | `plugins/image/` | `ImageProvider.generate` |
| Video | `plugins/video/` | `VideoProvider.generate` |
| SoM（决策） | `plugins/som/` | `SomProvider.decide` |

## 口诀

**引擎跑模型，Worker 管生命周期，Provider 接契约，Berth 管泊位，Route 出 API。**