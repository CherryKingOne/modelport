# ModelPort 规划文档（基于 DSH / Cordis 微内核思路）

> 状态：**设计草案，待评审**。本文只描述规划，不包含任何实现代码。
> 目标：为后续实现 TTS / SoM / ASR / LLM / Image / Video 等多类型模型提供一套**可扩展、可插拔、配置驱动**的目录结构与架构基线。

---

## 1. 调研结论：DSH 微内核的思路与方法

DSH（DeepSeek Harness）是开源 Agent Harness，其微内核采用 **Cordis**。核心方法论可提炼为 8 条：

| # | 方法 | 含义 | 对 ModelPort 的启发 |
|---|------|------|----------------------|
| 1 | **Everything is a Plugin（一切皆插件）** | 所有功能、服务、API 路由、甚至前端 UI 都是插件，统一 `apply(ctx, config)` 形态 | 每种模型类型、每个推理后端、每条 API 航线都是插件 |
| 2 | **Context 作为微内核容器** | 一个极小的 `ctx`，只负责插件加载、依赖注入、生命周期，本身不含业务 | ModelPort 内核只懂「插件 / 服务 / 生命周期」，不懂任何模型 |
| 3 | **依赖注入 + 惰性挂载** | `ctx.inject(['xxx'])` 声明依赖，依赖就绪才挂载，实现拓扑解耦 | 路由插件注入 `modelRegistry`，后端插件注入 `scheduler` |
| 4 | **Capability Seam（能力接缝）三元角色** | Service Definition（契约）/ Provider（实现）/ Consumer（消费者）完全解耦 | 抽象 `TTSProvider` / `ASRProvider`… 契约，vLLM/Whisper 等只做实现 |
| 5 | **Profile 配置驱动** | YAML 声明启用哪些插件与参数；切换 Profile 即切换系统能力，不改代码 | `profiles/*.yml` 决定「这个节点部署哪些模型、用哪个后端」 |
| 6 | **Include & Patch 增量补丁** | 基础 Profile + 局部补丁叠加，避免复制粘贴 | `base.yml` + `gpu-node.yml` 补丁组合出实际部署 |
| 7 | **作用域隔离（ctx.isolate）** | 同一进程内多会话/多租户能力隔离 | 多租户泊位隔离、不同项目独立模型视图 |
| 8 | **Schema 校验 + HMR 热重载** | 声明式配置校验；配置变更不重启进程即生效 | 模型配置热更新、泊位滚动升级不中断服务 |

> 参考实现：`civaapple-alt/mini-dsh`（Cordis 极简版）、`rootkiller6788/dsh-flow`（插件化微内核多智能体编排）。

**一句话概括**：*内核极小且稳定，能力全部插件化，靠配置装配，靠接缝解耦，靠隔离做多租户，靠热重载做运维。*

---

## 2. 领域映射：DSH 概念 → ModelPort 概念

| DSH / Cordis | ModelPort | 说明 |
|---|---|---|
| Cordis `Context` | **Kernel `mp`** | 微内核容器 |
| Plugin `apply(ctx, cfg)` | **Plugin** | 模型/后端/路由/横切能力 |
| Service Definition（Seam） | **能力接缝 `seams/*`** | TTS/ASR/LLM/Image/Video/SoM 抽象契约 |
| Service Provider | **Runtime Provider `providers/*`** | 具体推理后端适配器 |
| Consumer | **Route / Berth** | 消费模型能力的上层 |
| Profile (YAML) | **部署 Profile `profiles/*.yml`** | 节点级装配 |
| Preset | **租户/项目 Preset `presets/*.yml`** | 租户级装配 |
| `ctx.isolate` | **泊位隔离** | 多租户/多项目隔离 |
| Schemastery | **配置 Schema 校验** | 模型/后端配置校验 |
| HMR | **热重载 / 滚动升级** | 不重启换模型 |
| `ctx.effect()` | **泊位生命周期** | 进港/离港/健康检查/显存回收 |

### 2.1 领域术语（沿用 README）

| 术语 | 含义 |
|---|---|
| 泊位 Berth | 一个已部署的模型实例 |
| 进港 Docking | 模型部署上线 |
| 离港 Departure | 模型下线 |
| 航线 Route | 模型对外的 API 服务 |
| 港 Harbor | 整个 ModelPort 平台 |

---

## 3. 分层架构

```
┌───────────────────────────────────────────────────────────────┐
│  Apps           CLI / Server / Console（装配 Profile 启动）      │
├───────────────────────────────────────────────────────────────┤
│  Route 航线     Gateway · OpenAI 兼容 · 鉴权 · 限流 · 流式       │
├───────────────────────────────────────────────────────────────┤
│  Berth 泊位     Registry · Lifecycle · Scheduler · Version      │
├───────────────────────────────────────────────────────────────┤
│  Seams 能力接缝  TTS │ SoM │ ASR │ LLM │ Image │ Video 契约     │
├───────────────────────────────────────────────────────────────┤
│  Providers      vLLM · Whisper · Piper · ComfyUI · SAM …（可插拔）│
├───────────────────────────────────────────────────────────────┤
│  Platform 横切  Auth · Metrics · Logging · Quota · Catalog      │
├───────────────────────────────────────────────────────────────┤
│  Kernel 微内核  Context · DI · Lifecycle · Event · Schema · Isolate │
└───────────────────────────────────────────────────────────────┘
```

**依赖方向永远向下**：Route → Berth → Seams ← Providers；Kernel 不依赖任何上层。

### 3.1 各模态统一契约（示例签名，仅示意）

| 类型 | Seam 契约 | 典型 Provider / Runtime | 统一 API 方向 |
|---|---|---|---|
| LLM | `LLMProvider.chat(req)` | vLLM / TGI / Ollama / llama.cpp | `POST /v1/chat/completions` |
| TTS | `TTSProvider.synthesize(req)` | Piper / Coqui / CosyVoice | `POST /v1/audio/speech` |
| ASR | `ASRProvider.transcribe(req)` | faster-whisper / FunASR / SenseVoice | `POST /v1/audio/transcriptions` |
| Image | `ImageProvider.generate(req)` | ComfyUI / diffusers / SD WebUI | `POST /v1/images/generations` |
| Video | `VideoProvider.generate(req)` | ComfyUI / CogVideoX / AnimateDiff | `POST /v1/videos/generations` |
| SoM | `SoMProvider.mark(req)` | SAM / GroundingDINO / Set-of-Mark | `POST /v1/vision/som` |

> **关于 “som”**：本规划按「视觉标记/分割类模型（Set-of-Mark / Segment Anything 一类）」处理，作为一等公民模态。若你指的是别的含义（如语音相关），只需改 `seams/som` 的契约，目录结构不变。

### 3.2 关键设计原则

1. **内核零业务**：`packages/kernel` 不认识 TTS/LLM，只认「插件 / 服务 / 依赖 / 生命周期」。
2. **契约先行**：先定 `seams/*`，再写 `providers/*`，最后接 `route/*`。
3. **配置即部署**：新增一个模型 = 写一个 provider 包 + 在 profile 里加一行，不改内核。
4. **后端可换**：同一 Seam 可挂多个 Provider，用 Profile 切换（本地 vLLM ↔ 云端 TGI）。
5. **优雅降级**：Consumer 检测不到依赖服务时降级而非崩溃（对齐 DSH）。
6. **全栈对称（可选）**：若后续做 Web 控制台，Host 插件与 Client 插件同构（对齐 mini-dsh 的 client/server 对称模型）。

---

## 4. 目录结构树

见同目录 [`DIRECTORY_TREE.md`](./DIRECTORY_TREE.md)。

---

## 5. 实施路线图（建议）

| 阶段 | 目标 | 交付物 |
|---|---|---|
| **P0 骨架** | 搭 monorepo + Kernel + 一个 Echo Provider + CLI | `mp` 能起、能进港/离港假模型 |
| **P1 最短路径（TTS）** | Seam `tts` + Piper Provider + Route `/v1/audio/speech` | 端到端 TTS 跑通 |
| **P2 抽象通用层** | 抽象 `ModelService` 基类 + Registry + Lifecycle + Schema | 新增模型只写 provider |
| **P3 多模态** | 依次接 ASR / LLM / Image / Video / SoM | 6 类模态齐备 |
| **P4 泊位管理** | 调度器、版本管理、健康检查、指标、控制台 | 运维能力 |
| **P5 生产化** | 鉴权、配额、限流、Docker/K8s、OpenAI 兼容 | 可上线 |

---

## 6. 待你确认的决策点

1. **控制面语言**：本规划假设 **TypeScript + Cordis 风格微内核**（与 DSH 对齐）；推理 worker 用 **Python**（`runtimes/`）。是否接受？还是希望控制面也用 Python？
2. **内核实现**：直接用开源 `@cordisjs/core`，还是自研一个 API 兼容的极简 `packages/kernel`（推荐后者，降低依赖风险）？
3. **“som” 的确切含义**：Set-of-Mark / SAM 类视觉模型？还是其他？
4. **是否首版就要 Web 控制台**，还是先 CLI + 纯 API？
5. **部署形态**：单机 Docker Compose 优先，还是直接 K8s？

> 确认后我再进入 P0 骨架开发。