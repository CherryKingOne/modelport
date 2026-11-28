"""ModelPort CLI: assemble a profile into a kernel context and serve / manage.

Run directly with ``mp`` (installed) or ``./bin/mp`` (repo), no ``uv run`` needed.
"""

from __future__ import annotations

import argparse
import base64
import importlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from mp_cli.config import applyConfig
from mp_cli.progress import Spinner, StageBar, downloadFile
from mp_kernel import Context, load_profile

PLUGIN_REGISTRY = {
    "mp-berth": ("mp_berth", "BerthPlugin"),
    "mp-route": ("mp_route", "RoutePlugin"),
    "mp-tts-echo": ("mp_tts_echo", "TtsEchoProviderPlugin"),
    "mp-tts-indextts": ("mp_tts_indextts", "IndexTTSProviderPlugin"),
    "mp-llm-echo": ("mp_llm_echo", "EchoLLMProviderPlugin"),
    "mp-example-onnx": ("mp_example_onnx", "OnnxExampleProviderPlugin"),
}

DEFAULT_PROFILE = "profiles/base.yml"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FORMAT = "json"
DEFAULT_ACCESS_LOG = "json"
DEFAULT_LOG_FILE = "modelport.log"

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_CONNECTION = 3
EXIT_NOT_FOUND = 4

COMMANDS = (
    "serve ls get dock depart health metrics catalog version logs completion "
    "download chat tts asr generate som invoke doctor"
)


class CliError(Exception):
    def __init__(self, message: str, exitCode: int = EXIT_ERROR) -> None:
        super().__init__(message)
        self.exitCode = exitCode


def buildContext(profilePath: str) -> Context:
    ctx = Context()
    for entry in load_profile(profilePath):
        if entry.disabled:
            continue
        target = PLUGIN_REGISTRY.get(entry.name)
        if target is None:
            raise CliError(f"unknown plugin in profile: {entry.name}", EXIT_USAGE)
        moduleName, className = target
        pluginClass = getattr(importlib.import_module(moduleName), className)
        ctx.plugin(pluginClass(), entry.config)
    return ctx


def apiRequest(
    method: str,
    path: str,
    body: dict | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"http://{host}:{port}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:  # noqa: S310
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise CliError(
            f"HTTP {exc.code}: {detail}",
            EXIT_NOT_FOUND if exc.code == 404 else EXIT_ERROR,
        )
    except urllib.error.URLError as exc:
        raise CliError(f"connect failed: {exc.reason}", EXIT_CONNECTION)


def apiText(path: str, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> str:
    request = urllib.request.Request(f"http://{host}:{port}{path}")
    try:
        with urllib.request.urlopen(request) as response:  # noqa: S310
            return response.read().decode()
    except urllib.error.HTTPError as exc:
        raise CliError(f"HTTP {exc.code}", EXIT_NOT_FOUND if exc.code == 404 else EXIT_ERROR)
    except urllib.error.URLError as exc:
        raise CliError(f"connect failed: {exc.reason}", EXIT_CONNECTION)


def apiStream(path: str, body: dict, host: str = DEFAULT_HOST, port: int = DEFAULT_PORT):
    request = urllib.request.Request(
        f"http://{host}:{port}{path}",
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:  # noqa: S310
            for raw in response:
                yield raw.decode().rstrip("\n")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise CliError(f"HTTP {exc.code}: {detail}", EXIT_NOT_FOUND if exc.code == 404 else EXIT_ERROR)
    except urllib.error.URLError as exc:
        raise CliError(f"connect failed: {exc.reason}", EXIT_CONNECTION)


def printJson(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def printBerths(items: list[dict]) -> None:
    if not items:
        print("(no berths)")
        return
    columns = ["ID", "MODALITY", "PROVIDER", "VERSION", "STATUS"]
    rows = [
        [item["id"], item["modality"], item["provider"], item["version"], item["status"]]
        for item in items
    ]
    widths = [len(column) for column in columns]
    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))
    print("  ".join(column.ljust(widths[index]) for index, column in enumerate(columns)))
    for row in rows:
        print("  ".join(value.ljust(widths[index]) for index, value in enumerate(row)))


def cmdServe(args) -> None:
    import uvicorn

    from mp_kernel.logging import setupLogger
    from mp_route import create_app

    setupLogger(args.log_level, args.log_format, args.log_file)
    ctx = buildContext(args.profile)
    app = ctx.get("route") if ctx.has("route") else create_app(ctx)
    app.state.accessLog = args.access_log
    uvicorn.run(app, host=args.host, port=args.port, access_log=(args.access_log == "native"))


def cmdList(args) -> None:
    data = apiRequest("GET", "/v1/berths", host=args.host, port=args.port)
    printJson(data) if args.json else printBerths(data)


def cmdGet(args) -> None:
    data = apiRequest("GET", f"/v1/berths/{args.id}", host=args.host, port=args.port)
    printJson(data)


def cmdDock(args) -> None:
    config = json.loads(args.config) if args.config else {}
    body = {
        "id": args.id,
        "modality": args.modality,
        "provider": args.provider,
        "version": args.version,
        "config": config,
    }
    if args.model_path:
        body["model_path"] = args.model_path
    if args.engine:
        body["engine"] = args.engine
    if args.progress:
        with StageBar(args.id, args.host, args.port):
            data = apiRequest("POST", "/v1/berths", body, args.host, args.port)
    else:
        data = apiRequest("POST", "/v1/berths", body, args.host, args.port)
    printJson(data)


def cmdDepart(args) -> None:
    data = apiRequest("DELETE", f"/v1/berths/{args.id}", host=args.host, port=args.port)
    printJson(data)


def cmdHealth(args) -> None:
    data = apiRequest("GET", "/health", host=args.host, port=args.port)
    printJson(data) if args.json else print(f"status={data['status']} berths={data['berths']}")


def cmdMetrics(args) -> None:
    text = apiText("/metrics", args.host, args.port)
    print(text if text.strip() else "(no metrics)")


def cmdCatalog(args) -> None:
    data = apiRequest("GET", "/v1/catalog", host=args.host, port=args.port)
    if args.json:
        printJson(data)
        return
    print("PROVIDERS:", ", ".join(data.get("providers", [])) or "(none)")
    for item in data.get("items", []):
        print(f"{item['model']}  {item['modality']}  {item['provider']}")


def cmdVersion(args) -> None:
    from mp_cli import __version__

    print(f"modelport {__version__}")


def cmdLogs(args) -> None:
    path = Path(args.file or DEFAULT_LOG_FILE)
    if not path.exists():
        print(f"(no log file: {path})")
        return
    if args.follow:
        os.execvp("tail", ["tail", "-n", str(args.lines), "-f", str(path)])
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[-args.lines :]:
        print(line)


def cmdCompletion(args) -> None:
    if args.shell == "bash":
        print(
            f"""_mp_completion() {{
  local cur="${{COMP_WORDS[COMP_CWORD]}}"
  local cmds="{COMMANDS}"
  if [ "$COMP_CWORD" -eq 1 ]; then
    COMPREPLY=( $(compgen -W "$cmds" -- "$cur") )
  fi
}}
complete -F _mp_completion mp"""
        )
    elif args.shell == "zsh":
        print(
            f"""#compdef mp
_mp() {{
  local -a cmds
  cmds=({COMMANDS})
  _describe 'command' cmds
}}
_mp "$@" """
        )
    else:
        print(f"complete -c mp -f -a \"{COMMANDS}\"")


def cmdDownload(args) -> None:
    path = downloadFile(args.url, args.dest, args.name)
    print(path)


def cmdInvoke(args) -> None:
    payload = json.loads(args.payload) if args.payload else {}
    data = apiRequest(
        "POST", f"/v1/models/{args.id}/invoke", payload, args.host, args.port
    )
    printJson(data) if args.json else printJson(data)


def sendChat(args, messages: list[dict]) -> str:
    body = {"model": args.model, "messages": messages, "stream": args.stream}
    if args.stream:
        print("bot> ", end="", flush=True)
        content = ""
        for line in apiStream("/v1/chat/completions", body, args.host, args.port):
            if not line.startswith("data: "):
                continue
            payload = line[6:]
            if payload == "[DONE]":
                break
            data = json.loads(payload)
            delta = data.get("choices", [{}])[0].get("delta", {}).get("content", "")
            print(delta, end="", flush=True)
            content += delta
        print()
        return content
    data = apiRequest("POST", "/v1/chat/completions", body, args.host, args.port)
    content = data["choices"][0]["message"]["content"]
    print(f"bot> {content}")
    return content


def runChatRepl(args) -> None:
    messages: list[dict] = []
    print("ModelPort chat (interactive).")
    print("commands: /exit quit, /reset clear history, /history show history")
    while True:
        try:
            line = input("you> ").strip()
        except EOFError:
            print()
            break
        if not line:
            continue
        if line in ("/exit", "/quit"):
            break
        if line == "/reset":
            messages = []
            print("(history reset)")
            continue
        if line == "/history":
            printJson(messages)
            continue
        messages.append({"role": "user", "content": line})
        content = sendChat(args, messages)
        messages.append({"role": "assistant", "content": content})


def cmdChat(args) -> None:
    if args.interactive or not args.message:
        runChatRepl(args)
        return
    sendChat(args, [{"role": "user", "content": args.message}])


def cmdDoctor(args) -> None:
    """Report what an IndexTTS dock needs, without provisioning anything."""
    from mp_tts_indextts.provider import preflight

    config = json.loads(args.config) if args.config else {}
    if args.model_path:
        config["model_path"] = args.model_path
    report = preflight(config)
    if args.json:
        printJson(report)
        return
    print("IndexTTS preflight:")
    for check in report["checks"]:
        mark = "OK  " if check["ok"] else "FAIL"
        print(f"  [{mark}] {check['name']}: {check['detail']}")
    print("result:", "ready" if report["ok"] else "not ready")


def cmdTts(args) -> None:
    payload = {"text": args.text, "voice": args.voice}
    if args.lang:
        payload["lang"] = args.lang
    if args.speed != 1.0:
        payload["speed"] = args.speed
    if args.emo_text:
        payload["use_emo_text"] = True
        payload["emo_text"] = args.emo_text
    with Spinner(f"synthesizing {args.model} ..."):
        data = apiRequest(
            "POST",
            f"/v1/models/{args.model}/invoke",
            payload,
            args.host,
            args.port,
        )
    audio = base64.b64decode(data["audio_b64"])
    if args.out:
        Path(args.out).write_bytes(audio)
        print(f"saved: {args.out}")
    else:
        sys.stdout.buffer.write(audio)


def cmdAsr(args) -> None:
    audio = base64.b64encode(Path(args.file).read_bytes()).decode()
    with Spinner(f"transcribing {args.model} ..."):
        data = apiRequest(
            "POST",
            f"/v1/models/{args.model}/invoke",
            {"audio_b64": audio, "language": args.language},
            args.host,
            args.port,
        )
    print(data.get("text", ""))


def cmdGenerate(args) -> None:
    with Spinner(f"generating {args.type} with {args.model} ..."):
        data = apiRequest(
            "POST",
            f"/v1/models/{args.model}/invoke",
            {"prompt": args.prompt},
            args.host,
            args.port,
        )
    if args.type == "image":
        images = data.get("images_b64", [])
        if not images:
            raise CliError("no image returned")
        content = base64.b64decode(images[0])
    else:
        content = base64.b64decode(data["video_b64"])
    if args.out:
        Path(args.out).write_bytes(content)
        print(f"saved: {args.out}")
    else:
        sys.stdout.buffer.write(content)


def cmdSom(args) -> None:
    image = base64.b64encode(Path(args.image).read_bytes()).decode()
    with Spinner(f"marking {args.model} ..."):
        data = apiRequest(
            "POST",
            f"/v1/models/{args.model}/invoke",
            {"image_b64": image, "prompt": args.prompt},
            args.host,
            args.port,
        )
    printJson(data)


def addConnectionArgs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)


def buildParser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mp", description="ModelPort CLI")
    parser.add_argument("--version", action="version", version="modelport 0.1.0")
    sub = parser.add_subparsers(dest="command", required=True)

    serveParser = sub.add_parser("serve", help="start the API server")
    serveParser.add_argument("--profile", default=None)
    serveParser.add_argument("--host", default="0.0.0.0")
    serveParser.add_argument("--port", type=int, default=None)
    serveParser.add_argument("--access-log", choices=["json", "native", "off"], default=None)
    serveParser.add_argument("--log-format", choices=["json", "text"], default=None)
    serveParser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARN", "ERROR", "FATAL"], default=None)
    serveParser.add_argument("--log-file", default=None)
    serveParser.set_defaults(func=cmdServe)

    listParser = sub.add_parser("ls", help="list berths")
    addConnectionArgs(listParser)
    listParser.add_argument("--json", action="store_true")
    listParser.set_defaults(func=cmdList)

    getParser = sub.add_parser("get", help="get a berth")
    getParser.add_argument("id")
    addConnectionArgs(getParser)
    getParser.set_defaults(func=cmdGet)

    dockParser = sub.add_parser("dock", help="dock a model (create a berth)")
    dockParser.add_argument("--id", required=True)
    dockParser.add_argument("--modality", required=True)
    dockParser.add_argument("--provider", required=True)
    dockParser.add_argument("--version", default="latest")
    dockParser.add_argument("--config", default="{}", help="JSON config")
    dockParser.add_argument("--model-path", default=None, help="custom model file/dir path")
    dockParser.add_argument("--engine", default=None, help="inference engine")
    dockParser.add_argument("--progress", action="store_true", help="show loading progress")
    addConnectionArgs(dockParser)
    dockParser.set_defaults(func=cmdDock)

    departParser = sub.add_parser("depart", help="depart a model (remove a berth)")
    departParser.add_argument("id")
    addConnectionArgs(departParser)
    departParser.set_defaults(func=cmdDepart)

    healthParser = sub.add_parser("health", help="platform health")
    addConnectionArgs(healthParser)
    healthParser.add_argument("--json", action="store_true")
    healthParser.set_defaults(func=cmdHealth)

    metricsParser = sub.add_parser("metrics", help="print Prometheus metrics")
    addConnectionArgs(metricsParser)
    metricsParser.set_defaults(func=cmdMetrics)

    catalogParser = sub.add_parser("catalog", help="show model/provider catalog")
    addConnectionArgs(catalogParser)
    catalogParser.add_argument("--json", action="store_true")
    catalogParser.set_defaults(func=cmdCatalog)

    versionParser = sub.add_parser("version", help="show version")
    versionParser.set_defaults(func=cmdVersion)

    logsParser = sub.add_parser("logs", help="show logs")
    logsParser.add_argument("--file", default=None)
    logsParser.add_argument("--lines", type=int, default=50)
    logsParser.add_argument("--follow", action="store_true")
    logsParser.set_defaults(func=cmdLogs)

    completionParser = sub.add_parser("completion", help="print shell completion")
    completionParser.add_argument("shell", choices=["bash", "zsh", "fish"])
    completionParser.set_defaults(func=cmdCompletion)

    downloadParser = sub.add_parser("download", help="download a model with progress bar")
    downloadParser.add_argument("url")
    downloadParser.add_argument("--dest", default="models")
    downloadParser.add_argument("--name", default=None)
    downloadParser.set_defaults(func=cmdDownload)

    invokeParser = sub.add_parser("invoke", help="generic invoke on a berth")
    invokeParser.add_argument("--id", required=True)
    invokeParser.add_argument("--payload", default="{}", help="JSON payload")
    invokeParser.add_argument("--json", action="store_true")
    addConnectionArgs(invokeParser)
    invokeParser.set_defaults(func=cmdInvoke)

    chatParser = sub.add_parser("chat", help="chat with an LLM berth")
    chatParser.add_argument("--model", required=True)
    chatParser.add_argument("--message", default=None)
    chatParser.add_argument("--interactive", action="store_true", help="interactive chat REPL")
    chatParser.add_argument("--stream", action="store_true")
    addConnectionArgs(chatParser)
    chatParser.set_defaults(func=cmdChat)

    ttsParser = sub.add_parser("tts", help="text to speech")
    ttsParser.add_argument("--model", required=True)
    ttsParser.add_argument("--text", required=True)
    ttsParser.add_argument("--voice", default=None, help="reference audio (voice cloning)")
    ttsParser.add_argument("--lang", default=None, help="language: ZH/EN/JA/ES/AR (IndexTTS 2.5)")
    ttsParser.add_argument("--speed", type=float, default=1.0, help="speaking speed (IndexTTS 2.5)")
    ttsParser.add_argument("--emo-text", default=None, help="emotion description text")
    ttsParser.add_argument("--out", default=None)
    addConnectionArgs(ttsParser)
    ttsParser.set_defaults(func=cmdTts)

    asrParser = sub.add_parser("asr", help="speech to text")
    asrParser.add_argument("--model", required=True)
    asrParser.add_argument("--file", required=True)
    asrParser.add_argument("--language", default=None)
    addConnectionArgs(asrParser)
    asrParser.set_defaults(func=cmdAsr)

    generateParser = sub.add_parser("generate", help="generate image/video")
    generateParser.add_argument("--type", choices=["image", "video"], required=True)
    generateParser.add_argument("--model", required=True)
    generateParser.add_argument("--prompt", required=True)
    generateParser.add_argument("--out", default=None)
    addConnectionArgs(generateParser)
    generateParser.set_defaults(func=cmdGenerate)

    somParser = sub.add_parser("som", help="decision model (SoM)")
    somParser.add_argument("--model", required=True)
    somParser.add_argument("--image", required=True)
    somParser.add_argument("--prompt", default=None)
    addConnectionArgs(somParser)
    somParser.set_defaults(func=cmdSom)

    doctorParser = sub.add_parser("doctor", help="check IndexTTS prerequisites")
    doctorParser.add_argument("--config", default="{}", help="JSON config")
    doctorParser.add_argument("--model-path", default=None, help="model directory to check")
    doctorParser.add_argument("--json", action="store_true")
    doctorParser.set_defaults(func=cmdDoctor)

    return parser


def main() -> None:
    args = buildParser().parse_args()
    applyConfig(args)
    if getattr(args, "log_file", None) is None:
        args.log_file = ""
    try:
        args.func(args)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(exc.exitCode)
    except KeyboardInterrupt:
        sys.exit(EXIT_OK)


__all__ = ["buildContext", "apiRequest", "main"]