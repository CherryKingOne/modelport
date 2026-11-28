# 模港 ModelPort

> 聚合模型部署平台：让每个模型都有泊位，统一 API 出港。
>
> Unified model deployment platform — dock TTS, ASR and more behind a single API.

## 这是什么

模港（ModelPort）是一个聚合模型部署平台。把 TTS（语音合成）、ASR（语音识别）等各类模型一键部署成统一的服务接口，调用方不需要关心底层跑的是哪个模型、哪张卡、哪个推理框架——模型进港，服务出港。

架构借鉴 **DSH（DeepSeek Harness）/ Cordis 微内核**思路：**一切皆插件、内核零业务、配置驱动装配、能力接缝解耦**。

## 术语体系

| 术语 | 含义 |
| --- | --- |
| 泊位 Berth | 一个已部署的模型实例 |
| 进港 Docking | 模型部署上线 |
| 离港 Departure | 模型下线 |
| 航线 Route | 模型对外的 API 服务 |
| 港 Harbor | 整个 ModelPort 平台 |

## 目录结构（P0 已落地）

```text
modelport/
├── pyproject.toml            # uv workspace 根
├── profiles/base.yml         # 部署级 Profile（配置驱动装配）
├── apps/mp-cli/              # `mp` 命令行
├── packages/                 # 核心（非插件）
│   ├── mp-kernel/            # 微内核：Context/Plugin/Service/Event/Loader
│   ├── mp-seams/             # 六模态契约：tts/som/asr/llm/image/video
│   └── mp-runtime/           # 运行时 worker 基类 + 六模态桩（真实模型在此接入）
├── plugins/                  # 一切皆插件
│   ├── core/                 # mp-berth, mp-route
│   ├── tts/                  # mp-tts-echo（TTS 插件集中目录）
│   ├── asr/ llm/ image/ video/ som/   # 其他模态（同构）
│   ├── examples/             # mp-example-onnx（ONNX 真实模型）
│   └── platform/             # 横切插件（规划）
├── scripts/check_rules.py    # 代码规则校验
├── tests/                    # 离线冒烟测试
└── docs/                     # 规划 / API / 插件协议 / 代码规则
```

## 快速开始（uv 管理环境）

```bash
# 1. 安装 uv（如未安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. 同步依赖（自动创建 .venv 并安装 Python 3.12）
uv sync

# 3. 启动 API 服务（无需 uv run）
./bin/mp serve --port 8000
# 或安装到 PATH 后直接：mp serve --port 8000
#   scripts/install.sh

# 4. 另开终端：进港 / 查看 / 调用 / 离港
mp dock --id tts-1 --modality tts --provider echo-tts
mp ls
curl -s -X POST http://127.0.0.1:8000/v1/tts/synthesize \
  -H 'Content-Type: application/json' -d '{"text":"hello modelport"}'
mp depart --id tts-1
```

> **国内加速（中国大陆网络必看）**：`uv sync` 默认从 `files.pythonhosted.org` 拉包，
> 在国内常出现 `Failed to download ... network timeout`（`UV_HTTP_TIMEOUT` 30s 超时）。
> 任选一个镜像源，并同时加大超时：
>
> ```bash
> # 方法一：清华源
> UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple UV_HTTP_TIMEOUT=180 uv sync
>
> # 方法二：腾讯云源
> UV_DEFAULT_INDEX=https://mirrors.cloud.tencent.com/pypi/simple UV_HTTP_TIMEOUT=180 uv sync
> ```
>
> 也可写入 `uv.toml` 永久生效（团队共享）：
>
> ```toml
> [[index]]
> name = "tsinghua"
> url = "https://pypi.tuna.tsinghua.edu.cn/simple"
> default = true
> ```

离线自检（无需起服务）：

```bash
uv run python tests/smoke_offline.py   # -> offline smoke OK
```

## 代码规则（强制）

1. **类 / 函数禁止以 `_` 开头**（Python 魔术方法 `__init__` 等除外）。
2. **禁止相对导入**（`from .` / `from ..`），必须写完整包路径。

提交前校验：

```bash
uv run python scripts/check_rules.py   # -> OK
```

完整说明见 [`docs/rules/CODE_RULES.md`](docs/rules/CODE_RULES.md)。

> 当前为**框架骨架**：真实模型（TTS/ASR/LLM/Image/Video/SoM）在服务器上部署，
> 在 `packages/mp-runtime` 与 `packages/mp-provider-*` 中实现，无需改动内核。

## 真实模型 Demo（ONNX / MNIST，已跑通）

用 ONNX Runtime 加载一个 26KB 的 MNIST 模型，验证「运行时 → Provider → 泊位 → 网关」全链路：

```bash
# 1. 下载模型（示例，勿提交到 git）
mkdir -p /tmp/models
curl -sSL -o /tmp/models/mnist-12.onnx \
  https://github.com/onnx/models/raw/main/validated/vision/classification/mnist/model/mnist-12.onnx

# 2. 启动 demo profile
uv run mp serve --profile profiles/demo.yml --port 8001

# 3. 进港 + 调用
curl -s -X POST localhost:8001/v1/berths -H 'Content-Type: application/json' \
  -d '{"id":"mnist-1","modality":"demo","provider":"onnx-demo","config":{"model_path":"/tmp/models/mnist-12.onnx"}}'
curl -s -X POST localhost:8001/v1/models/mnist-1/invoke \
  -H 'Content-Type: application/json' -d '{}'
# -> {"label":6,"scores":[...]}  (真实推理结果)
```

## 真实 TTS：IndexTTS 全系（1.0 / 1.5 / 2 / 2.5）

一个插件 `mp-tts-indextts` 覆盖整个 IndexTTS 系列，版本按模型目录自动嗅探。
按官方方式装好仓库（`git clone && uv sync --all-extras`）后，插件**直接复用其 `.venv`**，
无需另建环境。

```bash
# 1. 启动服务
uv run mp serve --profile profiles/indextts.yml --port 8000

# 2. 进港（复用 index-tts/.venv）
MODEL=/data/models/IndexTTS-2.5
REPO=/data/index-tts
mp dock --id tts-1 --modality tts --provider indextts \
  --model-path $MODEL --config "{\"repo_path\":\"$REPO\"}" --progress

# 3. 合成
mp tts --model tts-1 --text "你好世界" --voice ref.wav --out hello.wav
mp tts --model tts-1 --text "Hello" --voice ref.wav --lang EN --out en.wav   # 2.5 多语言
```

预检（不装任何东西）：`mp doctor --model-path $MODEL --config "{\"repo_path\":\"$REPO\"}"`

完整参数（情感控制、语速、BF16/DeepSpeed、离线部署）见 [`docs/guides/INDEXTTS.md`](docs/guides/INDEXTTS.md)。

## CLI 命令（无需 uv run）

```bash
mp serve [--port 8000] [--profile profiles/base.yml]
mp ls [--json] [--port 8000]
mp get <id> [--port 8000]
mp dock --id tts-1 --modality tts --provider echo-tts [--config '{}'] [--model-path PATH] [--engine NAME]
mp dock --id tts-1 --modality tts --provider indextts --model-path /data/models/IndexTTS-2.5
mp depart <id>
mp health [--json]
mp metrics
mp catalog [--json]
mp version
mp logs [--file PATH] [--lines 50] [--follow]
mp completion bash|zsh|fish
mp tts --model tts-1 --text "你好" [--voice ref.wav] [--lang ZH] [--speed 1.0] [--emo-text "..."] [--out out.wav]
```

安装到 PATH：`scripts/install.sh`，或直接 `./bin/mp ...`。
配置文件：`~/.modelport/config.toml`（TOML，优先级：flags > env > 配置文件 > 默认）。

## API（P0）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| GET | `/v1/berths` | 泊位列表 |
| POST | `/v1/berths` | 进港（创建泊位） |
| DELETE | `/v1/berths/{id}` | 离港 |
| POST | `/v1/tts/synthesize` | TTS 调用（当前 echo 后端） |
| POST | `/v1/models/{id}/invoke` | 通用调用（任意 provider，透传 payload） |

## 核心特性（规划中）

- **一键进港**：选择模型，自动完成环境配置与部署，暴露统一 API
- **统一出港**：一套 API 协议覆盖所有模型类型，切换模型不改调用代码
- **泊位管理**：模型列表、状态监控、版本管理、弹性伸缩
- **多模态扩展**：从 TTS 起步，逐步支持 ASR、SoM、LLM、Image、Video

## 路线图

- [x] Phase 0：uv workspace 骨架 + 微内核 + 泊位 + echo 后端 + 网关 + CLI 跑通
- [ ] Phase 1：接入真实 TTS 模型（Piper / CosyVoice），统一 API 跑通最短路径
- [ ] Phase 2：接入 ASR 模型，抽象出通用的模型部署层
- [ ] Phase 3：泊位管理界面、监控与弹性伸缩
- [ ] Phase 4：开放更多模型类型（SoM、LLM、Image、Video）

## 文档

- [API 设计规范](docs/api/API_SPEC.md)
- [多协议支持](docs/api/PROTOCOLS.md)
- [后端接口设计](docs/api/BACKEND_DESIGN.md)
- [插件协议](docs/plugins/PLUGIN_PROTOCOL.md)
- [开发与使用文档（应用书）](docs/DEVELOPMENT_GUIDE.md)
- [代码规则](docs/rules/CODE_RULES.md)
- [错误码规范](docs/standards/ERROR_CODES.md)
- [日志规范](docs/standards/LOGGING.md)
- [指标规范](docs/standards/METRICS.md)
- [生产多模型日志示例](docs/standards/PRODUCTION_LOGS.md)
- [可观测协议](docs/standards/OBSERVABILITY_PROTOCOL.md)
- [推理引擎接入](docs/guides/INFERENCE_ENGINE.md)
- [自定义模型路径](docs/guides/MODEL_PATH.md)
- [指定推理引擎](docs/guides/ENGINE_SELECTION.md)
- [CLI 速查](docs/guides/CLI_CHEATSHEET.md)
- [CLI 设计](docs/planning/CLI_DESIGN.md)
- [架构规划](docs/planning/PLAN.md) / [目录树](docs/planning/DIRECTORY_TREE.md)

## 参与贡献

项目处于早期开发阶段，欢迎讨论架构与需求，Issue 和 PR 均可。

## License

TBD