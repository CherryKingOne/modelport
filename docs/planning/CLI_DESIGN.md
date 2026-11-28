# ModelPort CLI 设计与规划

> 目标：让 `mp` 成为**直接可用**的命令（无需 `uv run` 前缀），并覆盖日常操作。
> 状态：设计稿 + 包装脚本已落地；完整子命令按阶段实现。

## 1. 设计目标

1. **直接可用**：`mp serve`、`mp ls`、`mp dock ...`，不依赖 `uv run`。
2. **人机两用**：默认表格输出，脚本用 `--json`。
3. **配置统一**：flags > 环境变量 > 默认值。
4. **可发现**：`mp --help`、`mp <cmd> --help`、shell 补全。
5. **稳定退出码**：便于脚本判断。

## 2. 安装方式（推荐组合 A+C）

| 方案 | 命令 | 优点 | 缺点 |
|---|---|---|---|
| **A. 仓库包装脚本** | `./bin/mp serve` | 零安装、随仓库更新 | 需 `./` 或加 PATH |
| **B. uv tool 全局安装** | `uv tool install --editable .` | 真正全局 `mp` | 需一次性安装 |
| **C. 软链/包装到 PATH** | `scripts/install.sh` | 全局 + 随仓库 | 需执行一次 |
| D. uvx 临时 | `uvx --from . mp` | 隔离 | 每次解析较慢 |

**推荐**：开发用 A，使用用 C（`scripts/install.sh` 自动把 `bin/mp` 暴露到 `~/.local/bin/mp`），发布用 B。

## 3. 命令面（规划）

| 命令 | 说明 |
|---|---|
| `mp serve` | 启动 API 服务 |
| `mp ls` | 泊位列表 |
| `mp get <id>` | 泊位详情 |
| `mp dock` | 进港（创建泊位） |
| `mp depart <id>` | 离港 |
| `mp health` | 平台健康 |
| `mp metrics` | 打印 Prometheus 指标 |
| `mp catalog` | 模型/Provider 目录 |
| `mp version` | 版本信息 |
| `mp logs` | 查看日志（`--file --lines --follow`） |
| `mp completion <shell>` | 生成 bash/zsh/fish 补全 |

### 3.1 serve

```bash
mp serve [--host 0.0.0.0] [--port 30522] [--profile profiles/base.yml]
         [--log-level INFO] [--log-format json|text] [--access-log json|native|off]
```

### 3.2 dock

```bash
mp dock --id tts-1 --modality tts --provider echo-tts
        [--version latest] [--config '{"voice":"default"}']
```

### 3.3 输出与退出码

- 默认表格；`--json` 输出 JSON。
- 退出码：`0` 成功、`1` 通用错误、`2` 用法错误、`3` 连接失败、`4` 资源不存在。

## 4. 配置优先级

```text
命令行 flags  >  环境变量  >  配置文件  >  默认值
```

环境变量：

| 变量 | 默认 |
|---|---|
| `MP_HOST` | `127.0.0.1` |
| `MP_PORT` | `30522` |
| `MP_PROFILE` | `profiles/base.yml` |
| `MP_LOG_LEVEL` | `INFO` |
| `MP_LOG_FORMAT` | `json` |
| `MP_ACCESS_LOG` | `json` |
| `MP_CONFIG` | `~/.modelport/config.toml` |

配置文件为 **TOML**（`~/.modelport/config.toml`，可用 `MP_CONFIG` 覆盖），示例见 `config.example.toml`。

## 5. 实施阶段

| 阶段 | 内容 | 状态 |
|---|---|---|
| P0 | `bin/mp` 包装脚本 + `scripts/install.sh`，`./bin/mp` 可用 | ✅ |
| P1 | 根包暴露 `mp` 入口，`uv tool install --editable .` 全局安装 | ✅ |
| P2 | 补齐 `get/health/metrics/catalog/version` 子命令 | ✅ |
| P3 | `--json` 输出、表格化、退出码统一 | ✅ |
| P4 | shell 补全、配置优先级、文档 | ✅ |

## 6. 验收

```bash
./bin/mp --help          # 无需 uv run
mp --help                # install.sh 后
mp ls --json
mp dock --id tts-1 --modality tts --provider echo-tts
mp get tts-1
mp depart tts-1
```