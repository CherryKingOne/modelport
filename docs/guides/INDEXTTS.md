# IndexTTS 接入（全系版本：1.0 / 1.5 / 2 / 2.5）

> 一个插件 `mp-tts-indextts` 覆盖整个 IndexTTS 系列。版本差异（导入路径、构造参数、
> `infer` 参数）由 `adapters.py` 里的适配器吸收，Provider 本身与版本无关。

## 1. 前置条件

IndexTTS 官方仓库不是 PyPI 包，需要单独安装（插件在 `load()` 时才 import，未安装
不影响 `mp serve` 启动）：

```bash
cd /mnt/workspace
git clone https://github.com/index-tts/index-tts.git
cd index-tts
uv sync --all-extras --default-index https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple
```

模型目录（`--model-path` 指向它）需可写：首次运行会往 `hf_cache/` 补下
w2v-bert / campplus / bigvgan。国内建议：

```bash
export HF_ENDPOINT=https://hf-mirror.com
```

## 2. 启动服务

```bash
uv run mp serve --profile profiles/indextts.yml --port 8000
```

## 3. 进港

```bash
MODEL=/mnt/workspace/modelport/models/IndexTeam/IndexTTS-2.5

mp dock --id tts-1 --modality tts --provider indextts --model-path $MODEL --progress
```

`config.version` 默认 `auto`，按目录内容嗅探：

| 目录特征 | 识别版本 |
|---|---|
| 有 `codec.pth` | 2.5 |
| 有 `bpe.model` | 1.5 |
| 只有 `config.yaml` | 2 |

需要固定版本时显式指定：

```bash
mp dock --id tts-1 --modality tts --provider indextts \
  --model-path $MODEL --config '{"version":"2.5","use_bf16":true}'
```

## 4. 调用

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

## 5. 配置项（`--config` / profile）

| 键 | 适用版本 | 说明 |
|---|---|---|
| `model_path` | 全部 | 模型目录（必填） |
| `version` | 全部 | `auto`/`1`/`1.5`/`2`/`2.5`，默认 `auto` |
| `voice` | 全部 | 默认参考音频，payload 未传时使用 |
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

## 6. 请求级 payload（`invoke` / `/v1/models/{id}/invoke`）

`text`、`voice`、`speed`、`lang`、`emo_audio_prompt`、`emo_alpha`、`emo_vector`、
`use_emo_text`、`emo_text`、`use_random`、`duration_factor`、
`max_text_tokens_per_segment`、`verbose`。

未传的字段回落到 berth 配置；`speed` 在 2.5 上换算为 `duration_factor = 1/speed`。

## 7. 错误

| reason | 触发 |
|---|---|
| `MODEL_NOT_FOUND` | `model_path` 缺失/目录不存在/参考音频找不到 |
| `ENGINE_UNSUPPORTED` | `version` 不在 1/1.5/2/2.5/auto |
| `INVALID_REQUEST` | 未提供参考音频、text 为空 |
| `BERTH_LOAD_FAILED` | `indextts.*` 导入失败（官方仓库未安装） |
| `INFERENCE_FAILED` | 上游推理抛异常或产出空音频 |

## 8. 代码位置

```text
plugins/tts/mp-tts-indextts/
├── pyproject.toml
└── src/mp_tts_indextts/
    ├── __init__.py      # 导出
    ├── adapters.py      # 各版本适配器 + 版本嗅探
    └── provider.py      # IndexTTSProvider / IndexTTSProviderPlugin
```

新增 IndexTTS 版本时，只需在 `adapters.py` 加一个 `IndexTTSAdapter` 子类并挂到
`ADAPTERS`，Provider 无需改动。