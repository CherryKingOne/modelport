# ModelPort 开发与使用文档（应用书）

> 面向：在本项目上新增模型/插件、部署与调用 API 的开发者。
> 状态：P0 框架已落地；真实模型在服务器上接入。

## 1. 项目定位

ModelPort（模港）是聚合模型部署平台：把 TTS / ASR / LLM / Image / Video / SoM 等模型一键部署成统一 API。架构采用 DSH/Cordis 微内核思路——**一切皆插件、内核零业务、配置驱动装配、能力接缝解耦**。

## 2. 技术栈

| 项 | 选择 |
|---|---|
| 语言 | Python 3.12 |
| 包/环境 | uv（workspace + `.venv`） |
| 内核 | 自研 `mp-kernel`（Cordis 风格） |
| 网关 | FastAPI + Uvicorn |
| 配置 | YAML Profile |
| 推理 | `mp-runtime` worker（ONNX / PyTorch / 远程进程等） |

## 3. 目录结构

```text
modelport/
├── apps/mp-cli/                # 命令行与启动入口
├── packages/                   # 核心（非插件）
│   ├── mp-kernel/              # 微内核
│   ├── mp-seams/               # 六模态契约
│   └── mp-runtime/             # 推理 worker
├── plugins/                    # 一切皆插件
│   ├── core/                   # mp-berth, mp-route
│   ├── tts/ asr/ llm/ image/ video/ som/   # 按模态分组
│   ├── examples/               # mp-example-onnx
│   └── platform/               # 横切（规划）
├── profiles/                   # base.yml / demo.yml
├── docs/  scripts/  tests/
```

## 4. 环境准备与启动

```bash
# 安装 uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# 同步依赖
uv sync

# 国内网络：uv sync 超时（UV_HTTP_TIMEOUT 30s）时，改用镜像源并加大超时
UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple UV_HTTP_TIMEOUT=180 uv sync
# 或：UV_DEFAULT_INDEX=https://mirrors.cloud.tencent.com/pypi/simple UV_HTTP_TIMEOUT=180 uv sync

# 启动（默认 base profile）
uv run mp serve --port 8000

# 使用 demo profile（含 ONNX 示例）
uv run mp serve --profile profiles/demo.yml --port 8001
```

## 5. 核心概念

| 术语 | 含义 |
|---|---|
| Berth 泊位 | 一个已部署的模型实例 |
| Docking 进港 | 创建泊位（部署模型） |
| Departure 离港 | 删除泊位（下线模型） |
| Route 航线 | 对外 API |
| Provider | 把具体推理后端适配成能力 |
| Seam 能力接缝 | 模态抽象契约（`mp-seams`） |

## 6. 新增一个 TTS 插件（完整示例：Piper）

### 6.1 建目录

```text
plugins/tts/mp-tts-piper/
├── pyproject.toml
└── src/mp_tts_piper/__init__.py
```

`pyproject.toml`：

```toml
[project]
name = "mp-tts-piper"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["mp-kernel", "mp-seams", "mp-berth"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/mp_tts_piper"]
```

### 6.2 实现插件

`src/mp_tts_piper/__init__.py`：

```python
from mp_kernel import Plugin
from mp_seams.tts import TTSProvider, TTSRequest, TTSResult


class PiperTTS(TTSProvider):
    async def synthesize(self, req: TTSRequest) -> TTSResult:
        # 这里调用 Piper 生成音频；P0 可先返回占位
        audio = req.text.encode("utf-8")
        return TTSResult(audio=audio, mime="audio/wav")


class PiperProviderPlugin(Plugin):
    name = "mp-tts-piper"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("piper", lambda context, spec: PiperTTS(context, spec))
```

### 6.3 注册插件

`apps/mp-cli/src/mp_cli/main.py`：

```python
PLUGIN_REGISTRY = {
    # ...
    "mp-tts-piper": ("mp_tts_piper", "PiperProviderPlugin"),
}
```

### 6.4 启用插件

`profiles/base.yml`（或新建 `profiles/tts-piper.yml`）：

```yaml
plugins:
  - name: mp-berth
  - name: mp-tts-piper
  - name: mp-route
```

### 6.5 校验与运行

```bash
uv sync
uv run python scripts/check_rules.py     # 必须 OK
uv run mp serve --port 8000
```

## 7. 新增其他模态

把上面的 `tts` 换成对应模态，并实现对应 Seam：

| 模态 | Seam 方法 | 目录 | 包名前缀 |
|---|---|---|---|
| ASR | `ASRProvider.transcribe` | `plugins/asr/` | `mp-asr-` |
| LLM | `LLMProvider.chat` | `plugins/llm/` | `mp-llm-` |
| Image | `ImageProvider.generate` | `plugins/image/` | `mp-image-` |
| Video | `VideoProvider.generate` | `plugins/video/` | `mp-video-` |
| SoM | `SomProvider.decide` | `plugins/som/` | `mp-som-` |

## 8. 新增横切插件（鉴权/指标等）

放在 `plugins/platform/mp-<name>/`，实现 `apply(ctx, config)`，通过服务名被其他插件消费。例如 `mp-auth` 注册 `auth` 服务，`mp-route` 通过 `ctx.get("auth")` 校验。

## 9. API 调用

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康 |
| GET | `/v1/berths` | 泊位列表 |
| POST | `/v1/berths` | 进港 |
| DELETE | `/v1/berths/{id}` | 离港 |
| POST | `/v1/tts/synthesize` | TTS（echo） |
| POST | `/v1/models/{id}/invoke` | 通用调用 |

示例：

```bash
curl -s -X POST localhost:8000/v1/berths -H 'Content-Type: application/json' \
  -d '{"id":"tts-1","modality":"tts","provider":"echo-tts"}'

curl -s -X POST localhost:8000/v1/tts/synthesize \
  -H 'Content-Type: application/json' -d '{"text":"hello"}'
```

完整 API 设计见 `docs/api/API_SPEC.md`。

## 10. 代码规则（强制）

1. 类/函数禁止以 `_` 开头（魔术方法除外）。
2. 禁止相对导入，必须写完整包路径。

校验：

```bash
uv run python scripts/check_rules.py
```

## 11. 测试与提交

```bash
uv run python tests/smoke_offline.py     # 离线冒烟
uv run python scripts/check_rules.py     # 规则校验
git add -A && git commit -m "feat: ..."
git push
```

## 12. 路线图

- [x] P0 框架：内核/接缝/泊位/网关/CLI/规则
- [ ] P1 真实 TTS（Piper/CosyVoice）
- [ ] P2 ASR / LLM
- [ ] P3 Image / Video / SoM
- [ ] P4 泊位调度、监控、控制台
- [ ] P5 鉴权、配额、K8s、OpenAI 兼容