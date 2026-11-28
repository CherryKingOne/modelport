"""In-venv worker for the IndexTTS runtime.

This file runs *inside* the provisioned IndexTTS virtualenv (Python 3.11 + the
upstream ``indextts`` package). It must stay self-contained: no ModelPort
imports, no third-party imports beyond upstream + stdlib.

Protocol: newline-delimited JSON on stdin/stdout.

    -> {"op": "synthesize", "text": "...", "voice": "...", "out": "/tmp/x.wav", "options": {...}}
    <- {"ok": true, "audio": "/tmp/x.wav"}
    <- {"ok": false, "error": "...", "reason": "INFERENCE_FAILED"}

Model construction happens once at startup, so the expensive load is paid on
``mp dock`` and every later request is pure inference.
"""

import json
import os
import sys
import tempfile
import traceback

CONFIG = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
MODEL_DIR = CONFIG["model_dir"]
VERSION = str(CONFIG.get("version", "2.5"))
OPTIONS = CONFIG.get("options") or {}


def buildAdapter(version):
    """Import the upstream inference class for this release."""
    if version in ("1", "1.0", "1.5"):
        from indextts.infer import IndexTTS

        return {
            "version": "1.5",
            "supports_lang": False,
            "supports_duration": False,
            "create": lambda: IndexTTS(model_dir=MODEL_DIR, cfg_path=os.path.join(MODEL_DIR, "config.yaml")),
            "infer": lambda model, voice, text, out, opts: model.infer(voice, text, out),
        }

    if version == "2":
        from indextts.infer_v2 import IndexTTS2

        return {
            "version": "2",
            "supports_lang": False,
            "supports_duration": False,
            "create": lambda: IndexTTS2(
                cfg_path=os.path.join(MODEL_DIR, "config.yaml"),
                model_dir=MODEL_DIR,
                use_fp16=bool(OPTIONS.get("use_fp16", False)),
                use_cuda_kernel=OPTIONS.get("use_cuda_kernel", False),
                use_deepspeed=bool(OPTIONS.get("use_deepspeed", False)),
            ),
            "infer": lambda model, voice, text, out, opts: model.infer(
                spk_audio_prompt=voice,
                text=text,
                output_path=out,
                emo_audio_prompt=opts.get("emo_audio_prompt"),
                emo_alpha=float(opts.get("emo_alpha") or 1.0),
                emo_vector=opts.get("emo_vector"),
                use_emo_text=bool(opts.get("use_emo_text", False)),
                emo_text=opts.get("emo_text"),
                use_random=bool(opts.get("use_random", False)),
                verbose=bool(opts.get("verbose", False)),
                max_text_tokens_per_segment=int(opts.get("max_text_tokens_per_segment", 120)),
            ),
        }

    from indextts.infer_v2_5 import IndexTTS2

    return {
        "version": "2.5",
        "supports_lang": True,
        "supports_duration": True,
        "create": lambda: IndexTTS2(
            cfg_path=os.path.join(MODEL_DIR, "config.yaml"),
            model_dir=MODEL_DIR,
            use_bf16=bool(OPTIONS.get("use_bf16", False)),
            use_cuda_kernel=OPTIONS.get("use_cuda_kernel"),
            use_deepspeed=bool(OPTIONS.get("use_deepspeed", False)),
            use_accel=bool(OPTIONS.get("use_accel", False)),
            use_torch_compile=bool(OPTIONS.get("use_torch_compile", False)),
            use_qwen_emo=bool(OPTIONS.get("use_qwen_emo", False)),
            device=OPTIONS.get("device"),
        ),
        "infer": lambda model, voice, text, out, opts: model.infer(
            spk_audio_prompt=voice,
            text=text,
            output_path=out,
            lang=opts.get("lang") or "ZH",
            duration_factor=float(opts.get("duration_factor") or 1.0),
            emo_audio_prompt=opts.get("emo_audio_prompt"),
            emo_alpha=float(opts.get("emo_alpha") or 1.0),
            emo_vector=opts.get("emo_vector"),
            use_emo_text=bool(opts.get("use_emo_text", False)),
            emo_text=opts.get("emo_text"),
            use_random=bool(opts.get("use_random", False)),
            verbose=bool(opts.get("verbose", False)),
            max_text_tokens_per_segment=int(opts.get("max_text_tokens_per_segment", 120)),
        ),
    }


def reply(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    adapter = buildAdapter(VERSION)
    model = adapter["create"]()
    reply({"ok": True, "op": "ready", "version": adapter["version"]})

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            reply({"ok": False, "reason": "INVALID_REQUEST", "error": f"bad json: {exc}"})
            continue

        op = request.get("op")
        if op == "quit":
            reply({"ok": True, "op": "bye"})
            return
        if op != "synthesize":
            reply({"ok": False, "reason": "INVALID_REQUEST", "error": f"unsupported op: {op}"})
            continue

        text = request.get("text") or ""
        voice = request.get("voice")
        if not text:
            reply({"ok": False, "reason": "INVALID_REQUEST", "error": "text must not be empty"})
            continue
        if not voice:
            reply({"ok": False, "reason": "INVALID_REQUEST", "error": "voice is required"})
            continue

        handle, outPath = tempfile.mkstemp(prefix="mp-indextts-", suffix=".wav")
        os.close(handle)
        try:
            adapter["infer"](model, voice, text, outPath, request.get("options") or {})
            size = os.path.getsize(outPath)
            reply({"ok": True, "op": "result", "audio": outPath, "size": size})
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            reply({"ok": False, "reason": "INFERENCE_FAILED", "error": str(exc)})


if __name__ == "__main__":
    main()