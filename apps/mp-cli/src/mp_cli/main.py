"""ModelPort CLI: assemble a profile into a kernel context and serve / manage."""

from __future__ import annotations

import argparse
import importlib
import json
import urllib.request

from mp_kernel import Context, load_profile

# Plugin name -> (module path, class name). Loaded lazily so heavy providers
# (e.g. onnxruntime) are only imported when their profile entry is used.
PLUGIN_REGISTRY = {
    "mp-berth": ("mp_berth", "BerthPlugin"),
    "mp-tts-echo": ("mp_tts_echo", "TtsEchoProviderPlugin"),
    "mp-example-onnx": ("mp_example_onnx", "OnnxExampleProviderPlugin"),
    "mp-route": ("mp_route", "RoutePlugin"),
}

DEFAULT_PROFILE = "profiles/base.yml"
DEFAULT_PORT = 8000


def build_context(profilePath: str) -> Context:
    ctx = Context()
    for entry in load_profile(profilePath):
        if entry.disabled:
            continue
        target = PLUGIN_REGISTRY.get(entry.name)
        if target is None:
            raise SystemExit(f"unknown plugin in profile: {entry.name}")
        moduleName, className = target
        pluginClass = getattr(importlib.import_module(moduleName), className)
        ctx.plugin(pluginClass(), entry.config)
    return ctx


def apiRequest(method: str, path: str, body: dict | None = None, port: int = DEFAULT_PORT) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:  # noqa: S310
        return json.loads(response.read().decode())


def cmdServe(args) -> None:
    import uvicorn

    from mp_kernel.logging import setupLogger
    from mp_route import create_app

    setupLogger(args.log_level, args.log_format)
    ctx = build_context(args.profile)
    app = ctx.get("route") if ctx.has("route") else create_app(ctx)
    app.state.accessLog = args.access_log
    uvicorn.run(app, host=args.host, port=args.port, access_log=(args.access_log == "native"))


def cmdList(args) -> None:
    print(json.dumps(apiRequest("GET", "/v1/berths", port=args.port), ensure_ascii=False, indent=2))


def cmdDock(args) -> None:
    body = {
        "id": args.id,
        "modality": args.modality,
        "provider": args.provider,
        "version": args.version,
    }
    print(json.dumps(apiRequest("POST", "/v1/berths", body, args.port), ensure_ascii=False, indent=2))


def cmdDepart(args) -> None:
    print(
        json.dumps(
            apiRequest("DELETE", f"/v1/berths/{args.id}", port=args.port),
            ensure_ascii=False,
            indent=2,
        )
    )


def buildParser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mp", description="ModelPort CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    serveParser = sub.add_parser("serve", help="start the API server")
    serveParser.add_argument("--profile", default=DEFAULT_PROFILE)
    serveParser.add_argument("--host", default="0.0.0.0")
    serveParser.add_argument("--port", type=int, default=DEFAULT_PORT)
    serveParser.add_argument(
        "--access-log",
        choices=["json", "native", "off"],
        default="json",
        help="access log mode: json (structured, default) / native (uvicorn) / off",
    )
    serveParser.add_argument(
        "--log-format",
        choices=["json", "text"],
        default="json",
        help="application log format: json (default) / text (vLLM-like)",
    )
    serveParser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARN", "ERROR", "FATAL"],
        default="INFO",
        help="application log level (default INFO)",
    )
    serveParser.set_defaults(func=cmdServe)

    listParser = sub.add_parser("ls", help="list berths")
    listParser.add_argument("--port", type=int, default=DEFAULT_PORT)
    listParser.set_defaults(func=cmdList)

    dockParser = sub.add_parser("dock", help="dock a model (create a berth)")
    dockParser.add_argument("--id", required=True)
    dockParser.add_argument("--modality", required=True)
    dockParser.add_argument("--provider", required=True)
    dockParser.add_argument("--version", default="latest")
    dockParser.add_argument("--port", type=int, default=DEFAULT_PORT)
    dockParser.set_defaults(func=cmdDock)

    departParser = sub.add_parser("depart", help="depart a model (remove a berth)")
    departParser.add_argument("--id", required=True)
    departParser.add_argument("--port", type=int, default=DEFAULT_PORT)
    departParser.set_defaults(func=cmdDepart)

    return parser


def main() -> None:
    args = buildParser().parse_args()
    args.func(args)


__all__ = ["build_context", "apiRequest", "main"]