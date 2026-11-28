# IndexTTS 接入（全系版本：1.0 / 1.5 / 2 / 2.5）

> 一个插件 `mp-tts-indextts` 覆盖整个 IndexTTS 系列。**你不需要 clone 任何仓库、不需要装任何包**——
> 首次 `mp dock` 时插件自动把对应版本的官方运行时装进独立 venv 并缓存。

## 1. 安装（官方方式，装一次永久可用）

```bash
git clone https://github.com/index-tts/index-tts.git
cd index-tts
pip install -U uv
uv sync --all-extras
```

装完就有了 `index-tts/.venv`，插件**直接复用它，不再建任何环境**。

要求：Python 3.10–3.11、NVIDIA GPU、推理约 6 GB 显存。

## 2. 启动服务

```bash
cd /mnt/workspace/modelport
uv run mp serve --profile profiles/indextts.yml --port 8000
```

## 3. 进港（挂载模型）

```bash
MODEL=/mnt/workspace/modelport/models/IndexTeam/IndexTTS-2.5
REPO=/mnt/workspace/index-tts

mp dock --id tts-1 --modality tts --provider indextts \
  --model-path $MODEL \
  --config "{\"repo_path\":\"$REPO\"}" \
  --progress
```

`repo_path` 指向 clone 目录，插件自动找到其中的 `.venv/bin/python` 并复用。

成功返回 `{"id":"tts-1","status":"docked"}`。

## 4. 调用

> 加 `--progress` 可看到实时阶段条与已耗时，服务端日志同步打印
> `indextts.runtime.*` 事件。

```bash
# 基础（参考音频做音色克隆）
mp tts --model tts-1 --text "你好世界" --voice ref.wav --out hello.wav

# 2.5：多语言 + 语速
mp tts --model tts-1 --text "Hello world" --voice ref.wav --lang EN --out en.wav
mp tts --model tts-1 --text "慢一点" --voice ref.wav --speed 0.8 --out slow.wav

# 2.5：情感描述文本（需 config.use_qwen_emo=true）
mp tts --model tts-1 --text "对不起嘛！" --voice ref.wav --emo-text "委屈巴巴" --out emo.wav
```

HTTP 等价写法：

```bash
curl -X POST localhost:8000/v1/tts/synthesize -H 'Content-Type: application/json' \
  -d '{"text":"你好世界","voice":"ref.wav","lang":"ZH"}'
```

## 5. 版本自动识别

`config.version` 默认 `auto`，按模型目录内容嗅探：

| 目录特征 | 识别版本 | 装的 tag |
|---|---|---|
| 有 `codec.pth` | 2.5 | `v2.5.0` |
| 有 `bpe.model` | 1.5 | `v1.5.0` |
| 只有 `config.yaml` | 2 | `v2.0.0` |

需要固定版本或让多个版本共存时显式指定：

```bash
mp dock --id tts-v2 --modality tts --provider indextts \
  --model-path /data/models/IndexTTS-2 \
  --config '{"version":"2","use_fp16":true}'
```

## 6. 配置项（`--config` / profile）

| 键 | 适用版本 | 说明 |
|---|---|---|
| `model_path` | 全部 | 模型目录（必填） |
| `version` | 全部 | `auto`/`1`/`1.5`/`2`/`2.5`，默认 `auto` |
| `voice` | 全部 | 默认参考音频，payload 未传时使用 |
| `repo_path` | 全部 | index-tts clone 目录，复用其 `.venv`（推荐） |
| `python` | 全部 | 直接指定解释器（已装 indextts 的环境） |
| `runtime_root` | 全部 | 自建 venv 的缓存根目录，默认 `~/.modelport/runtimes` |
| `python_version` | 全部 | 自建 venv 用的 Python，默认 `3.11` |
| `index_url` | 全部 | 额外 wheel 源（如公司镜像） |
| `lang` | 2.5 | 默认语言，默认 `ZH` |
| `use_bf16` | 2.5 | BF16 推理（省显存） |
| `use_fp16` | 2 | FP16 推理 |
| `use_cuda_kernel` | 2 / 2.5 | BigVGAN 融合 CUDA 核 |
| `use_deepspeed` | 2 / 2.5 | DeepSpeed 加速（可能变慢，需实测） |
| `use_accel` | 2.5 | GPT2 加速引擎（需 `flash_attn`） |
| `use_torch_compile` | 2.5 | `torch.compile` 优化 s2mel |
| `use_qwen_emo` | 2.5 | 加载 QwenEmotion（`use_emo_text` 必需） |
| `device` | 2.5 | 如 `cuda:0` / `cpu`，默认自动 |
| `emo_alpha` | 2 / 2.5 | 情感权重 0.0–1.0 |
| `use_emo_text` | 2 / 2.5 | 从文本推断情感 |
| `use_random` | 2 / 2.5 | 情感随机采样（降低音色保真度） |
| `max_text_tokens_per_segment` | 全部 | 分句最大 token，默认 120 |

## 7. 请求级 payload（`invoke` / `/v1/models/{id}/invoke`）

`text`、`voice`、`speed`、`lang`、`emo_audio_prompt`、`emo_alpha`、`emo_vector`、
`use_emo_text`、`emo_text`、`use_random`、`duration_factor`、
`max_text_tokens_per_segment`、`verbose`。

未传的字段回落到 berth 配置；`speed` 在 2.5 上换算为 `duration_factor = 1/speed`。

## 8. 环境解析顺序

插件按下列顺序找可用解释器，第一个命中即用：

1. `config.python` —— 显式指定的解释器（需已装 `indextts`）
2. `config.repo_path` 下的 `.venv/bin/python` —— 官方 `uv sync --all-extras` 产物
3. `runtime_root/indextts-<版本>/` —— 之前自建并缓存的 venv
4. 都没有才自建：优先系统 `python3.11`，否则让 uv 下载解释器

用 `mp doctor` 可预检（不装任何东西）：

```bash
mp doctor --model-path $MODEL --config '{"repo_path":"/mnt/workspace/index-tts"}'
```

输出示例：

```
IndexTTS preflight:
  [OK  ] model_path: /mnt/.../IndexTTS-2.5
  [OK  ] version: 2.5 (auto-detected)
  [OK  ] repo_venv: /mnt/workspace/index-tts/.venv/bin/python
  [OK  ] python: /mnt/workspace/index-tts/.venv/bin/python (from repo .venv)
  [OK  ] uv: /root/.local/bin/uv
  [OK  ] spec: -e /mnt/workspace/index-tts
result: ready
```

## 9. 离线 / 内网部署

无法访问 GitHub 时，用本地 clone 代替 git 安装：

```bash
mp dock --id tts-1 --modality tts --provider indextts \
  --model-path $MODEL \
  --config '{"repo_path":"/data/index-tts"}'
```

配合内网 wheel 源：

```bash
--config '{"index_url":"https://mirrors.aliyun.com/pypi/simple"}'
```

## 10. 错误

| reason | 触发 |
|---|---|
| `MODEL_NOT_FOUND` | `model_path` 缺失/目录不存在/参考音频找不到 |
| `ENGINE_UNSUPPORTED` | `version` 不在 1/1.5/2/2.5/auto |
| `INVALID_REQUEST` | 未提供参考音频、text 为空 |
| `BERTH_LOAD_FAILED` | `config.python` 无法 import indextts、venv 创建失败、上游安装失败、worker 启动/超时 |
| `INFERENCE_FAILED` | 上游推理抛异常或产出空音频 |

## 11. 代码位置

```text
plugins/tts/mp-tts-indextts/
├── pyproject.toml
└── src/mp_tts_indextts/
    ├── __init__.py      # 导出
    ├── adapters.py      # 各版本适配器 + 版本嗅探（供文档/校验用）
    ├── runtime.py       # 独立 venv 供给 + 版本→git tag 映射
    ├── worker.py        # 跑在 venv 内的自包含推理进程
    └── provider.py      # IndexTTSProvider / Plugin（管 worker 生命周期）
```

新增 IndexTTS 版本时：在 `runtime.py` 的 `VERSION_TAGS` 加 tag，在 `worker.py`
的 `buildAdapter` 加分支，并在 `adapters.py` 挂一个适配器（供 `auto` 嗅探）。