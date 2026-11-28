# ModelPort 目录结构树（当前实现 + 规划）

> 当前为 P0 框架骨架；标注「规划」的为后续扩展，尚未创建。
> 技术：uv workspace + Python 3.12；控制面与运行时均为 Python。

```text
modelport/
├── pyproject.toml                  # uv workspace 根
│                                   # members: packages/*, plugins/*/*, apps/*
├── uv.lock
├── .python-version
├── README.md
│
├── apps/                           # 启动入口
│   └── mp-cli/                     # `mp` 命令：serve/ls/dock/depart
│       ├── pyproject.toml
│       └── src/mp_cli/
│           ├── __init__.py
│           └── main.py             # Profile 装配 + 插件惰性加载
│
├── packages/                       # 核心（非插件）
│   ├── mp-kernel/                  # 微内核：Context/Plugin/Service/Event/Loader
│   │   └── src/mp_kernel/
│   │       ├── context.py  plugin.py  service.py
│   │       └── events.py   loader.py
│   ├── mp-seams/                   # 六模态能力接缝（抽象契约）
│   │   └── src/mp_seams/
│   │       ├── model.py
│   │       └── tts.py asr.py llm.py image.py video.py som.py
│   └── mp-runtime/                 # 运行时 worker（真实模型接入点）
│       └── src/mp_runtime/
│           ├── base.py
│           └── tts.py asr.py llm.py image.py video.py som.py
│
├── plugins/                        # 一切皆插件
│   ├── README.md
│   ├── core/                       # 核心插件
│   │   ├── mp-berth/               # 泊位：BerthPlugin -> berth 服务
│   │   │   └── src/mp_berth/{__init__,manager,registry}.py
│   │   └── mp-route/               # 网关：RoutePlugin -> route 服务
│   │       └── src/mp_route/{__init__,gateway}.py
│   ├── tts/                        # TTS 插件
│   │   └── mp-tts-echo/            # 假 TTS（联调）
│   ├── asr/ llm/ image/ video/ som/  # 其他模态（同构，规划）
│   ├── examples/                   # 非模态示例
│   │   └── mp-example-onnx/        # ONNX 真实模型（参考）
│   └── platform/                   # 横切插件（规划）
│
├── profiles/                       # 配置驱动装配
│   ├── base.yml                    # berth + echo + route
│   └── demo.yml                    # + onnx-demo
│
├── docs/                           # 文档
│   ├── api/API_SPEC.md
│   ├── plugins/PLUGIN_PROTOCOL.md
│   ├── DEVELOPMENT_GUIDE.md
│   ├── rules/CODE_RULES.md
│   └── planning/{PLAN,DIRECTORY_TREE}.md
│
├── scripts/check_rules.py          # 规则校验
├── tests/smoke_offline.py          # 离线冒烟
└── src/modelport/__init__.py       # 根包占位
```

## 规划扩展（暂未创建）

```text
plugins/
└── platform/                       # 横切插件
    ├── mp-plugin-auth/             # 鉴权
    ├── mp-plugin-metrics/          # 指标
    ├── mp-plugin-logging/          # 日志
    ├── mp-plugin-quota/            # 配额
    └── mp-plugin-catalog/          # 模型目录
```

## 目录职责

| 目录 | 职责 | 稳定性 |
|---|---|---|
| `packages/mp-kernel` | 微内核（插件/DI/生命周期/Schema/隔离） | 稳定 |
| `packages/mp-seams` | 六模态契约 | 稳定 |
| `packages/mp-runtime` | 推理 worker（真实模型） | 高频扩展 |
| `plugins/core` | 泊位、网关等核心插件 | 稳定 |
| `plugins/providers` | 各推理后端适配 | 高频扩展 |
| `plugins/platform` | 鉴权/指标/配额等 | 按需 |
| `profiles` | 部署装配 | 高频变更 |
| `apps/mp-cli` | 启动入口 | 稳定 |

## 新增模型的标准动作

1. `packages/mp-runtime/<modality>.py` 实现推理；
2. `plugins/providers/mp-provider-<x>/` 实现 Provider；
3. `profiles/*.yml` 增加一行；
4. 全程不改内核。