# TTS 插件

集中管理所有 TTS（语音合成）Provider。

```text
tts/
├── mp-tts-echo/      # 联调假后端（echo-tts）
├── mp-tts-piper/     # 规划：本地 Piper
└── mp-tts-cosyvoice/ # 规划：CosyVoice
```

每个子目录是一个独立包（`pyproject.toml` + `src/mp_tts_<name>/`），在 `profiles/*.yml` 中按 `name` 启停。