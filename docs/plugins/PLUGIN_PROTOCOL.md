# ModelPort 插件协议

> 一句话：**内核只提供容器，能力全部是插件；插件通过 `apply(ctx, config)` 注册服务，其他插件按服务名取用。**

## 1. 三个核心接口

### 1.1 Plugin（插件）

```python
from mp_kernel import Plugin

class MyPlugin(Plugin):
    name = "mp-my-plugin"          # 与 profile 中的 name 一致

    def apply(self, ctx, config: dict) -> None:
        ...                        # 注册服务 / 工厂 / 路由 / 事件
```

- `name`：插件唯一标识。
- `apply`：唯一入口，`config` 来自 profile。

### 1.2 Context（容器）

| 方法 | 作用 |
|---|---|
| `ctx.set(name, service)` | 注册命名服务 |
| `ctx.get(name)` | 取服务（找不到向父上下文回溯） |
| `ctx.has(name)` | 判断服务是否存在 |
| `ctx.plugin(plugin, config)` | 应用插件 |
| `ctx.effect(fn)` | 注册生命周期；`fn` 返回的函数是 disposer |
| `ctx.on(event, fn)` / `ctx.emit(event, **kw)` | 事件 |
| `ctx.isolate()` | 隔离子上下文（多租户） |
| `await ctx.dispose()` | 逆序执行 disposer |

### 1.3 Service（服务）

```python
from mp_kernel import Service

class MyService(Service):
    name = "my-service"
```

注册：`ctx.set("my-service", MyService(ctx))`；消费：`ctx.get("my-service")`。

## 2. 装配流程

```text
mp serve --profile profiles/base.yml
   │
   ├─ load_profile()                 # 读 YAML -> [PluginEntry(name, config, disabled)]
   │
   ├─ PLUGIN_REGISTRY[name]          # 惰性 import 模块 + 取插件类
   │
   ├─ ctx.plugin(instance, config)   # 调用 apply(ctx, config)
   │
   └─ ctx.get("route")               # 取网关服务并启动
```

`PLUGIN_REGISTRY`（`apps/mp-cli/src/mp_cli/main.py`）：

```python
PLUGIN_REGISTRY = {
    "mp-berth": ("mp_berth", "BerthPlugin"),
    "mp-route": ("mp_route", "RoutePlugin"),
    "mp-tts-echo": ("mp_tts_echo", "TtsEchoProviderPlugin"),
    "mp-tts-indextts": ("mp_tts_indextts", "IndexTTSProviderPlugin"),
    "mp-example-onnx": ("mp_example_onnx", "OnnxExampleProviderPlugin"),
}
```

> 惰性加载：profile 用到才 import，重依赖（onnxruntime/torch）不拖慢核心。

## 3. Provider 协议（能力接缝）

Provider 插件把「工厂」注册到泊位管理器：

```python
from mp_kernel import Plugin

class MyProviderPlugin(Plugin):
    name = "mp-tts-my"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("my", lambda context, spec: MyProvider(context, spec))
```

- 工厂签名：`(ctx, spec: ModelSpec) -> ModelService`
- `ModelService` 契约：

| 方法 | 说明 |
|---|---|
| `async load()` | 加载模型/运行时 |
| `async unload()` | 卸载、释放资源 |
| `health() -> bool` | 健康状态 |
| `async invoke(payload) -> dict` | 统一调用 |

模态专用契约在 `mp-seams`：`TTSProvider.synthesize`、`ASRProvider.transcribe`、`LLMProvider.chat`、`ImageProvider.generate`、`VideoProvider.generate`、`SomProvider.decide`，最终都收敛到 `invoke`。

## 4. 插件分类与清单

| 插件名 | 位置 | 类型 | 注册 |
|---|---|---|---|
| `mp-berth` | `plugins/core/mp-berth` | 核心 | 服务 `berth` |
| `mp-route` | `plugins/core/mp-route` | 核心 | 服务 `route`（FastAPI） |
| `mp-tts-echo` | `plugins/tts/mp-tts-echo` | TTS | 工厂 `echo-tts` |
| `mp-tts-indextts` | `plugins/tts/mp-tts-indextts` | TTS | 工厂 `indextts`（IndexTTS 全系，运行时自动装到独立 venv） |
| `mp-example-onnx` | `plugins/examples/mp-example-onnx` | 示例 | 工厂 `onnx-demo` |
| `mp-asr-*` / `mp-llm-*` / `mp-image-*` / `mp-video-*` / `mp-som-*` | `plugins/<modality>/` | 模态 | 规划 |
| `mp-auth` / `mp-metrics` / ... | `plugins/platform/` | 横切 | 规划 |

## 5. 新增插件（通用步骤）

1. 建目录：`plugins/<modality>/mp-<modality>-<name>/`。
2. `pyproject.toml`：依赖 `mp-kernel`（按需 `mp-seams`/`mp-berth`）。
3. `src/mp_<modality>_<name>/__init__.py`：实现插件类。
4. `PLUGIN_REGISTRY` 注册：`"mp-<modality>-<name>": ("mp_<modality>_<name>", "XxxPlugin")`。
5. `profiles/*.yml` 加一行 `- name: mp-<modality>-<name>`。
6. `uv sync` + `uv run python scripts/check_rules.py`。

## 6. 代码模板

```python
from mp_kernel import Plugin, Service

class MyService(Service):
    name = "my-service"

class MyPlugin(Plugin):
    name = "mp-my-plugin"

    def apply(self, ctx, config):
        ctx.set("my-service", MyService(ctx))
```

## 7. 约定

- 类/函数禁止以 `_` 开头；禁止相对导入（见 `docs/rules/CODE_RULES.md`）。
- 插件只通过 `ctx.get(服务名)` 使用契约，不假设其他插件内部实现。
- 插件应可重复 `apply`、可 `dispose`，无悬挂资源。
- 重依赖放独立插件包，靠 profile 惰性加载。

## 8. 常见问题

**Q：插件之间怎么调用？**
A：只通过服务名。`ctx.get("berth")`、`ctx.get("route")`。

**Q：插件如何知道配置？**
A：`apply(ctx, config)` 的 `config` 来自 profile 中该插件的 `config` 字段。

**Q：如何关闭一个插件？**
A：profile 中设 `disabled: true`，或直接删掉该行。

**Q：如何替换 TTS 后端？**
A：profile 里把 `mp-tts-echo` 换成 `mp-tts-piper`，调用代码不变。