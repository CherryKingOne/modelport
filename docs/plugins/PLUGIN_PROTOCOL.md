# ModelPort 插件协议

> 版本：v0.1（当前实现）｜状态：框架已落地，随开发演进。

## 1. 设计原则

沿用 DSH / Cordis 微内核思路：

- **一切皆插件**：能力、服务、路由、横切逻辑都以插件形态存在。
- **内核零业务**：`mp-kernel` 只提供容器、依赖、生命周期、事件、配置加载。
- **契约解耦**：插件之间只依赖「服务契约」，不依赖彼此内部实现。
- **配置装配**：`profiles/*.yml` 决定启用哪些插件，改配置不改代码。

## 2. 核心接口

### 2.1 Plugin（插件基类）

```python
from mp_kernel import Plugin

class MyPlugin(Plugin):
    name = "mp-my-plugin"

    def apply(self, ctx, config: dict) -> None:
        # 注册服务 / 工厂 / 路由 / 事件监听
        ...
```

- `name`：插件唯一名，与 profile 中的 `name` 对应。
- `apply(ctx, config)`：唯一入口；`config` 来自 profile 中该插件的 `config`。

### 2.2 Context（微内核容器）

| 方法 | 作用 |
|---|---|
| `ctx.set(name, service)` | 注册命名服务 |
| `ctx.get(name)` | 取服务（找不到向父上下文回溯） |
| `ctx.has(name)` | 是否存在服务 |
| `ctx.plugin(plugin, config)` | 应用一个插件 |
| `ctx.effect(fn)` | 注册生命周期；`fn` 返回的函数作为 disposer |
| `ctx.on(event, handler)` / `ctx.emit(event, **kw)` | 事件总线 |
| `ctx.isolate()` | 创建隔离子上下文（多租户/多会话） |
| `await ctx.dispose()` | 逆序执行 disposer 并销毁子上下文 |

### 2.3 Service（服务基类）

```python
from mp_kernel import Service

class MyService(Service):
    name = "my-service"
```

服务通过 `ctx.set("my-service", MyService(ctx))` 注册，插件用 `ctx.get("my-service")` 消费。

### 2.4 配置加载（Profile）

`profiles/*.yml`：

```yaml
plugins:
  - name: mp-berth
  - name: mp-provider-echo
    config: {}
  - name: mp-route
    disabled: true
```

`load_profile(path)` 返回 `list[PluginEntry(name, config, disabled)]`。

## 3. 装配与生命周期

```
mp serve --profile profiles/demo.yml
        │
        ▼
load_profile()  ──► 逐条解析 PluginEntry
        │
        ▼
PLUGIN_REGISTRY[name] ──► 惰性 import 模块 + 取插件类
        │
        ▼
ctx.plugin(instance, config) ──► apply(ctx, config)
        │
        ▼
create_app(ctx) ──► 构建 FastAPI 网关
        │
        ▼
uvicorn.run(app)  ──► 服务运行
        │
        ▼
关闭时 await ctx.dispose()  ──► 逆序 disposer
```

插件注册表（`apps/mp-cli/src/mp_cli/main.py`）：

```python
PLUGIN_REGISTRY = {
    "mp-berth": ("mp_berth", "BerthPlugin"),
    "mp-provider-echo": ("mp_provider_echo", "EchoProviderPlugin"),
    "mp-provider-onnx-demo": ("mp_provider_onnx_demo", "OnnxDemoProviderPlugin"),
}
```

> 惰性加载：只有 profile 用到时才 import，避免重依赖（如 onnxruntime）拖慢核心启动。

## 4. Provider 协议（能力接缝）

Provider 是「能力接缝」的实现方，由插件注册到泊位管理器：

```python
class MyProviderPlugin(Plugin):
    name = "mp-provider-xxx"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("xxx", lambda context, spec: XxxProvider(context, spec))
```

Provider 工厂签名：`(ctx, spec: ModelSpec) -> ModelService`。

`ModelService` 契约：

| 方法 | 说明 |
|---|---|
| `async load()` | 加载模型/运行时 |
| `async unload()` | 卸载、释放显存 |
| `health() -> bool` | 健康状态 |
| `async invoke(payload: dict) -> dict` | 统一调用入口 |

各模态在 `mp-seams` 中定义专用契约（`TTSProvider.synthesize`、`ASRProvider.transcribe`、`LLMProvider.chat`、`ImageProvider.generate`、`VideoProvider.generate`、`SoMProvider.mark`），并统一收敛到 `invoke`。

## 5. 当前插件清单

| 插件名 | 包 | 类型 | 注册内容 |
|---|---|---|---|
| `mp-berth` | `mp-berth` | 内核/泊位 | 服务 `berth`（`BerthManager`：注册表、进港/离港、健康） |
| `mp-provider-echo` | `mp-provider-echo` | Provider | 工厂 `echo-tts`（假 TTS，联调用） |
| `mp-provider-onnx-demo` | `mp-provider-onnx-demo` | Provider | 工厂 `onnx-demo`（ONNX Runtime 真实模型，参考实现） |
| `mp-route`（规划） | `mp-route` | 路由 | 将 `create_app(ctx)` 形式化为插件，注册网关服务 |
| `mp-auth` / `mp-metrics` / `mp-logging` / `mp-quota` / `mp-catalog`（规划） | `mp-platform-*` | 横切 | 鉴权、指标、日志、配额、模型目录 |

> 运行时 worker（`mp-runtime`）不是插件，而是被 Provider 包装的计算后端。

## 6. 如何新增一个插件

1. 建包 `packages/mp-<name>/`，`pyproject.toml` 依赖 `mp-kernel`（按需 `mp-seams`/`mp-berth`）。
2. 写插件类，实现 `apply(ctx, config)`。
3. 在 `PLUGIN_REGISTRY` 注册 `"mp-<name>": ("mp_<name>", "XxxPlugin")`。
4. 在 `profiles/*.yml` 增加一行启用。
5. 运行 `uv run python scripts/check_rules.py` 确认规则。

模板：

```python
from mp_kernel import Plugin, Service

class XxxService(Service):
    name = "xxx"

class XxxPlugin(Plugin):
    name = "mp-xxx"

    def apply(self, ctx, config):
        ctx.set("xxx", XxxService(ctx))
        ctx.effect(lambda: (ctx.emit("xxx.ready")))  # 返回 disposer 可选
```

## 7. 约定与限制

- 类/函数禁止以 `_` 开头；禁止相对导入（见 `docs/rules/CODE_RULES.md`）。
- 插件不得假设其他插件内部实现，只通过 `ctx.get(服务名)` 使用契约。
- 插件应可重复 `apply` 且可 `dispose`（幂等、无悬挂资源）。
- 重依赖（onnxruntime、torch 等）应放在独立 provider 包，靠 profile 惰性加载。

## 8. 演进计划

- [ ] 配置 Schema 校验（声明式，非法配置启动即报错）
- [ ] 插件热重载（HMR）
- [ ] `mp-route` 插件化，路由可插拔
- [ ] 多租户 `ctx.isolate` 泊位隔离
- [ ] 插件市场/清单（`mp catalog`）