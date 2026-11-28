# 插件目录

所有插件集中在此，**一切皆插件**。按角色分层：

```text
plugins/
├── core/                    # 核心插件（平台运行必需）
│   ├── mp-berth/            # 泊位管理：注册 berth 服务（进港/离港/健康）
│   └── mp-route/            # 网关：注册 route 服务（FastAPI 应用）
└── providers/               # 能力提供方（按模型/后端扩展）
    ├── mp-provider-echo/         # 假 TTS（联调）
    └── mp-provider-onnx-demo/    # ONNX 真实模型（参考实现）
```

## 插件分类

| 类别 | 位置 | 职责 | 示例 |
|---|---|---|---|
| 核心插件 | `plugins/core/` | 平台必需的服务 | `mp-berth`、`mp-route` |
| Provider 插件 | `plugins/providers/` | 把具体推理后端适配成能力 | `mp-provider-echo`、`mp-provider-onnx-demo` |
| 横切插件（规划） | `plugins/platform/` | 鉴权、指标、日志、配额、目录 | `mp-plugin-auth` 等 |

> 运行时 worker（`packages/mp-runtime`）不是插件，是被 Provider 包装的计算后端。

## 新增插件

1. 在 `plugins/core/` 或 `plugins/providers/` 下建目录 + `pyproject.toml`。
2. 实现 `Plugin.apply(ctx, config)`。
3. 在 `apps/mp-cli/src/mp_cli/main.py` 的 `PLUGIN_REGISTRY` 注册：
   `"mp-xxx": ("mp_xxx", "XxxPlugin")`。
4. 在 `profiles/*.yml` 增加一行启用。
5. `uv run python scripts/check_rules.py` 校验。

详见 [`docs/plugins/PLUGIN_PROTOCOL.md`](../docs/plugins/PLUGIN_PROTOCOL.md)。