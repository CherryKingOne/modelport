# ModelPort 目录结构树（规划稿）

> 说明：以下为**目标结构**，尚未创建。`[核心]` 必须稳定；`[可插拔]` 按模态/后端扩展；`[可选]` 视路线决定。
> 技术假设：pnpm monorepo + TypeScript（控制面）/ Python（推理 worker）。

```text
modelport/
├── package.json                      # 根工作区与脚本
├── pnpm-workspace.yaml               # pnpm monorepo
├── tsconfig.base.json                # 基础 TS 配置
├── turbo.json                        # 任务编排（可选）
├── .gitignore
├── README.md
│
├── docs/                             # 文档
│   └── planning/
│       ├── PLAN.md                   # 总规划（本套文档）
│       └── DIRECTORY_TREE.md         # 本文件
│
├── profiles/                         # [配置] 部署级 Profile：决定节点装配哪些插件/模型/后端
│   ├── base.yml                      # 最小内核 + 注册表 + 网关
│   ├── local.yml                     # 本机开发（Echo/CPU 后端）
│   ├── gpu-node.yml                  # GPU 节点（vLLM/Whisper/ComfyUI）
│   ├── all-modalities.yml            # 六模态全开
│   └── include-patch.example.yml     # Include & Patch 组合示例
│
├── presets/                          # [配置] 租户/项目级 Preset
│   ├── default.yml
│   └── tenant-a.yml
│
├── apps/                             # [装配] 启动入口
│   ├── cli/                          # `mp` 命令行：进港/离港/ls/logs
│   ├── server/                       # 控制面 + 数据面 API 启动入口
│   └── console/                      # [可选] Web 管理台（泊位/监控）
│
├── packages/
│   │
│   ├── kernel/                       # [核心] 微内核（零业务）
│   │   └── src/
│   │       ├── context.ts            # Context 容器
│   │       ├── plugin.ts             # 插件定义与 apply
│   │       ├── service.ts            # 服务注册/解析
│   │       ├── inject.ts             # 依赖注入 + 惰性挂载
│   │       ├── effect.ts             # 生命周期与 Disposer
│   │       ├── event.ts              # 事件总线
│   │       ├── schema.ts             # 配置 Schema 校验
│   │       ├── isolate.ts            # 作用域隔离（多租户）
│   │       ├── loader.ts             # Profile 加载 + Include/Patch
│   │       └── index.ts
│   │
│   ├── seams/                        # [核心] 能力接缝（抽象契约，不含实现）
│   │   ├── model/                    # ModelService 基类 + 通用请求/响应类型
│   │   ├── llm/                      # LLMProvider 契约
│   │   ├── tts/                      # TTSProvider 契约
│   │   ├── asr/                      # ASRProvider 契约
│   │   ├── image/                    # ImageProvider 契约
│   │   ├── video/                    # VideoProvider 契约
│   │   └── som/                      # SoMProvider 契约
│   │
│   ├── providers/                    # [可插拔] 能力提供方（具体推理后端适配）
│   │   ├── runtime-echo/             # 假后端（测试/骨架）
│   │   ├── runtime-vllm/             # LLM
│   │   ├── runtime-whisper/          # ASR（faster-whisper）
│   │   ├── runtime-piper/            # TTS
│   │   ├── runtime-comfyui/          # Image / Video
│   │   ├── runtime-sam/              # SoM
│   │   └── runtime-*/                # 更多后端按需新增
│   │
│   ├── berth/                        # [核心] 泊位管理
│   │   ├── registry/                 # 模型注册表（模型清单/元数据/权重路径）
│   │   ├── lifecycle/                # 进港/离港/健康检查/显存回收
│   │   ├── scheduler/                # GPU/资源调度与排队
│   │   └── version/                  # 版本管理与滚动升级
│   │
│   ├── route/                        # [核心] 航线（统一出港 API）
│   │   ├── gateway/                  # HTTP/gRPC 路由与分发
│   │   ├── openai-compat/            # OpenAI 兼容协议层
│   │   ├── middleware/               # 鉴权/限流/日志/追踪
│   │   └── stream/                   # SSE / WebSocket 流式
│   │
│   ├── platform/                     # [可插拔] 横切能力
│   │   ├── auth/                     # 认证鉴权
│   │   ├── metrics/                  # 指标（Prometheus）
│   │   ├── logging/                  # 结构化日志
│   │   ├── quota/                    # 配额与计费
│   │   └── catalog/                  # 模型目录（可拉取清单）
│   │
│   └── shared/                       # [核心] 共享
│       ├── types/                    # 公共类型
│       ├── utils/                    # 工具
│       └── config/                   # 配置读取辅助
│
├── runtimes/                         # [可插拔] Python 推理 worker（被 provider 调用）
│   ├── pyproject.toml
│   └── mp_runtime/
│       ├── base.py                   # worker 基类（加载/卸载/推理）
│       ├── llm.py
│       ├── tts.py
│       ├── asr.py
│       ├── image.py
│       ├── video.py
│       └── som.py
│
├── models/                           # [数据] 模型清单与权重挂载点（权重不入 git）
│   ├── catalog.yml                   # 可部署模型清单
│   └── .gitkeep
│
├── deploy/                           # [运维] 部署清单
│   ├── docker/
│   │   ├── Dockerfile.control
│   │   └── Dockerfile.runtime
│   ├── compose/
│   │   └── docker-compose.yml
│   └── k8s/
│
├── test/                             # 测试
│   ├── unit/
│   ├── integration/
│   └── e2e/
│
└── .github/                          # CI（可选）
    └── workflows/
```

## 目录职责速查

| 目录 | 职责 | 稳定性 |
|---|---|---|
| `packages/kernel` | 微内核，插件/DI/生命周期/Schema/隔离 | 稳定，少改 |
| `packages/seams` | 各模态抽象契约 | 稳定，先定 |
| `packages/providers` | 后端适配器，新增模型主要在这里 | 高频扩展 |
| `packages/berth` | 泊位注册/生命周期/调度/版本 | 稳定 |
| `packages/route` | 统一 API 出港 | 稳定 |
| `packages/platform` | 鉴权/指标/配额等横切 | 按需 |
| `profiles` `presets` | 配置驱动装配 | 高频变更 |
| `runtimes` | Python 推理实现 | 高频扩展 |
| `apps` | 启动入口 | 稳定 |

## 新增一个模型类型的标准动作

1. 在 `packages/seams/<type>/` 定义契约；
2. 在 `packages/providers/runtime-*/` 实现 Provider；
3. 在 `runtimes/mp_runtime/<type>.py` 写推理 worker（如需）；
4. 在 `profiles/*.yml` 增加一行启用；
5. 在 `packages/route/openai-compat/` 暴露统一路由（或复用通用路由）。

> 全程**不改内核**。