# 插件目录

所有插件集中在此，**一切皆插件**。按「模态优先」组织：

```text
plugins/
├── core/                    # 平台核心插件
│   ├── mp-berth/            # 泊位管理（berth 服务）
│   └── mp-route/            # 网关（route 服务）
├── tts/                     # TTS 类插件
│   └── mp-tts-echo/         # 联调假后端
├── asr/  llm/  image/  video/  som/   # 其他模态（同构）
├── examples/                # 非模态示例
│   └── mp-example-onnx/     # ONNX 真实模型
└── platform/                # 横切插件（auth/metrics/...）
```

## 分类

| 类别 | 位置 | 职责 |
|---|---|---|
| 核心插件 | `plugins/core/` | 平台必需服务（泊位、网关） |
| 模态插件 | `plugins/<modality>/` | 该模态的所有 Provider |
| 示例 | `plugins/examples/` | 参考实现，非正式模态 |
| 横切插件 | `plugins/platform/` | 鉴权、指标、日志、配额、目录 |

## 命名约定

- 目录：`plugins/<modality>/<plugin>`
- 包名：`mp-<modality>-<name>`（如 `mp-tts-piper`）
- 模块：`mp_<modality>_<name>`（如 `mp_tts_piper`）
- 插件类：`XxxProviderPlugin`，`name = "mp-<modality>-<name>"`

## 新增插件

1. 在对应模态目录下建包 + `pyproject.toml`。
2. 实现 `Plugin.apply(ctx, config)`。
3. 在 `apps/mp-cli/src/mp_cli/main.py` 的 `PLUGIN_REGISTRY` 注册。
4. 在 `profiles/*.yml` 加一行启用。
5. `uv run python scripts/check_rules.py`。

完整说明见 [`docs/plugins/PLUGIN_PROTOCOL.md`](../docs/plugins/PLUGIN_PROTOCOL.md) 与 [`docs/DEVELOPMENT_GUIDE.md`](../docs/DEVELOPMENT_GUIDE.md)。