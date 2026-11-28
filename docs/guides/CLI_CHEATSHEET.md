# ModelPort CLI 速查（含进度条）

> 直接 `mp ...`，无需 `uv run`。安装：`scripts/install.sh` 或 `./bin/mp`。

## 1. 命令总表

| 命令 | 说明 |
|---|---|
| `mp serve` | 启动 API 服务 |
| `mp ls` / `mp get <id>` | 泊位列表 / 详情 |
| `mp dock` | 进港（加载模型，支持 `--progress`） |
| `mp depart <id>` | 离港 |
| `mp health` / `mp metrics` / `mp catalog` | 健康 / 指标 / 目录 |
| `mp download <url>` | 下载模型（**进度条**） |
| `mp chat` | 对话（支持 `--stream` 流式） |
| `mp tts` | 语音合成 |
| `mp asr` | 语音识别 |
| `mp generate` | 图像/视频生成 |
| `mp som` | 决策模型（SoM） |
| `mp invoke` | 通用调用 |
| `mp logs` / `mp completion` / `mp version` | 日志 / 补全 / 版本 |

## 2. 下载模型（进度条）

```bash
mp download https://example.com/models/mnist-12.onnx --dest models
# [████████████░░░░░░░░] 62.3% 12.4MB/20.0MB 8.5MB/s
```

- `--dest` 默认 `models/`
- `--name` 自定义文件名

## 3. 加载模型（进度提示）

```bash
mp dock --id tts-1 --modality tts --provider echo-tts --progress
# | loading tts-1 ...
```

真实模型（IndexTTS 全系，见 [`docs/guides/INDEXTTS.md`](INDEXTTS.md)）：

```bash
mp dock --id tts-1 --modality tts --provider indextts \
  --model-path /data/models/IndexTTS-2.5 --progress
mp tts --model tts-1 --text "你好世界" --voice ref.wav --out hello.wav
```

> 首次进港会自动把官方运行时装进 `~/.modelport/runtimes/indextts-<版本>/`，耗时几分钟。

自定义路径 + 引擎：

```bash
mp dock --id m1 --modality demo --provider onnx-demo \
  --engine onnxruntime --model-path /data/models/mnist-12.onnx --progress
```

## 4. 推理 / 对话 / 生成

### 对话（LLM）
```bash
# 单次
mp chat --model llm-1 --message "你好"

# 交互式（推荐，类似 llama.cpp / vLLM 客户端）
mp chat --model llm-1 --interactive
# you> 你好
# bot> ...
# you> /history   # 查看多轮历史
# you> /reset     # 清空历史
# you> /exit      # 退出

# 流式逐字
mp chat --model llm-1 --message "讲个故事" --stream
```

**两个终端用法**：
```bash
# 终端 A：启动服务（请求日志实时打印）
mp serve --port 8000

# 终端 B：进港 + 交互对话
mp dock --id llm-1 --modality llm --provider echo-llm
mp chat --model llm-1 --interactive
```

> 服务端一个端口（默认 8000），客户端 CLI 连同一端口；服务端终端可看到 `http.access` / `inference.invoke` 日志。

### TTS
```bash
mp tts --model tts-1 --text "你好世界" --out hello.wav

# IndexTTS 2.5：多语言 / 语速 / 情感描述
mp tts --model tts-1 --text "Hello" --voice ref.wav --lang EN --out en.wav
mp tts --model tts-1 --text "慢一点" --voice ref.wav --speed 0.8 --out slow.wav
mp tts --model tts-1 --text "对不起嘛！" --voice ref.wav --emo-text "委屈巴巴" --out emo.wav
```

### ASR
```bash
mp asr --model asr-1 --file input.wav
```

### 图像 / 视频生成
```bash
mp generate --type image --model img-1 --prompt "a cat" --out cat.png
mp generate --type video --model vid-1 --prompt "a river" --out river.mp4
```

### SoM（决策模型）
```bash
mp som --model som-1 --image input.png --prompt "mark people"
```

### 通用调用
```bash
mp invoke --id m1 --payload '{"text":"hi"}'
```

## 5. 管理

```bash
mp ls
mp ls --json
mp get tts-1
mp catalog
mp health
mp metrics
mp depart tts-1
mp logs --lines 100 --follow
```

## 6. 配置

`~/.modelport/config.toml`：

```toml
host = "127.0.0.1"
port = 8000
profile = "profiles/base.yml"
log_level = "INFO"
log_format = "json"
access_log = "json"
```

优先级：**flags > env > 配置文件 > 默认**。

## 7. 退出码

| 码 | 含义 |
|---|---|
| 0 | 成功 |
| 1 | 通用错误 |
| 2 | 用法错误 |
| 3 | 连接失败 |
| 4 | 资源不存在 |

## 8. 典型流程

```bash
mp serve &
mp download https://.../model.onnx --dest models
mp dock --id m1 --modality demo --provider onnx-demo --model-path models/model.onnx --progress
mp chat --model llm-1 --message "hello" --stream
mp tts --model tts-1 --text "hello" --out hello.wav
mp ls
```