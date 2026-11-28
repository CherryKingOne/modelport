"""ModelPort CLI: assemble a profile into a kernel context and serve / manage.

Run directly with ``mp`` (installed) or ``./bin/mp`` (repo), no ``uv run`` needed.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from mp_cli.config import applyConfig
from mp_kernel import Context, load_profile

PLUGIN_REGISTRY = {
    "mp-berth": ("mp_berth", "BerthPlugin"),
    "mp-route": ("mp_route", "RoutePlugin"),
    "mp-tts-echo": ("mp_tts_echo", "TtsEchoProviderPlugin"),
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

COMMANDS = "serve ls get dock depart health metrics catalog version logs completion"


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
    dockParser.add_argument("--engine", default=None, help="inference engine, e.g. onnxruntime/vllm")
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