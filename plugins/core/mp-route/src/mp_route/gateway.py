"""ModelPort route: the unified outbound API (FastAPI application factory)."""

from __future__ import annotations

import json
import time
from typing import Any

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, StreamingResponse
from mp_berth.manager import BerthManager
from mp_kernel.errors import ModelPortError
from mp_kernel.logging import getLogger
from mp_route.metrics import Metrics
from mp_route.middleware import RequestContextMiddleware, installErrorHandlers
from mp_seams.model import ModelSpec
from pydantic import BaseModel

logger = getLogger("route")


class DockRequest(BaseModel):
    id: str
    modality: str
    provider: str
    version: str = "latest"
    model_path: str | None = None
    engine: str | None = None
    config: dict[str, Any] = {}


class TTSRequestModel(BaseModel):
    text: str
    voice: str | None = None
    speed: float = 1.0
    lang: str | None = None
    emo_text: str | None = None
    berth_id: str | None = None


class ChatRequest(BaseModel):
    model: str
    messages: list[dict[str, Any]]
    stream: bool = False
    max_tokens: int | None = None
    temperature: float = 0.7


def create_app(ctx) -> FastAPI:
    app = FastAPI(title="ModelPort", version="0.1.0")
    app.state.accessLog = "json"
    app.add_middleware(RequestContextMiddleware)
    installErrorHandlers(app)
    berth: BerthManager = ctx.get("berth")
    metrics = Metrics()
    app.state.metrics = metrics

    @app.get("/metrics")
    async def metricsEndpoint():
        return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")

    @app.get("/health")
    async def health():
        return {"status": "ok", "berths": len(berth.list())}

    @app.get("/v1/berths")
    async def list_berths():
        return [
            {
                "id": b.id,
                "modality": b.spec.modality,
                "provider": b.spec.provider,
                "version": b.spec.version,
                "status": b.status,
            }
            for b in berth.list()
        ]

    @app.get("/v1/berths/{berth_id}")
    async def get_berth(berth_id: str):
        target = berth.get(berth_id)
        if target is None:
            raise ModelPortError(
                "BERTH_NOT_FOUND",
                detail=f"berth '{berth_id}' does not exist",
                metadata={"berthId": berth_id},
            )
        return {
            "id": target.id,
            "modality": target.spec.modality,
            "provider": target.spec.provider,
            "version": target.spec.version,
            "status": target.status,
        }

    @app.get("/v1/providers")
    async def providers():
        return {"providers": berth.available_providers()}

    @app.get("/v1/catalog")
    async def catalog():
        return {
            "items": [
                {
                    "model": b.id,
                    "modality": b.spec.modality,
                    "provider": b.spec.provider,
                    "version": b.spec.version,
                    "capabilities": [b.spec.modality],
                }
                for b in berth.list()
            ],
            "providers": berth.available_providers(),
        }

    @app.post("/v1/berths")
    async def dock(req: DockRequest):
        config = dict(req.config)
        if req.model_path:
            config["model_path"] = req.model_path
        if req.engine:
            config["engine"] = req.engine
        spec = ModelSpec(
            id=req.id,
            modality=req.modality,
            provider=req.provider,
            version=req.version,
            config=config,
        )
        try:
            berth_obj = await berth.dock(spec)
        except ValueError as exc:
            message = str(exc)
            if "already exists" in message:
                raise ModelPortError("BERTH_EXISTS", detail=message, metadata={"berthId": req.id})
            if "unknown provider" in message:
                raise ModelPortError(
                    "PROVIDER_UNKNOWN",
                    detail=message,
                    metadata={"provider": req.provider},
                )
            raise ModelPortError("INVALID_REQUEST", detail=message)
        return {"id": berth_obj.id, "status": berth_obj.status}

    @app.delete("/v1/berths/{berth_id}")
    async def depart(berth_id: str):
        try:
            await berth.depart(berth_id)
        except ValueError as exc:
            raise ModelPortError(
                "BERTH_NOT_FOUND",
                detail=str(exc),
                metadata={"berthId": berth_id},
            )
        return {"id": berth_id, "status": "departed"}

    @app.get("/v1/berths/{berth_id}/progress")
    async def berth_progress(berth_id: str):
        """Live load progress for a berth that is still docking."""
        entry = berth.progressOf(berth_id)
        if entry is None:
            return {"berthId": berth_id, "stage": "unknown", "percent": 0.0, "detail": ""}
        return entry

    @app.post("/v1/tts/synthesize")
    async def tts_synthesize(req: TTSRequestModel):
        candidates = berth.find_by_modality("tts")
        if req.berth_id:
            candidates = [b for b in candidates if b.id == req.berth_id]
        if not candidates:
            raise ModelPortError(
                "NO_AVAILABLE_BERTH",
                detail="no tts berth available",
                metadata={"modality": "tts"},
            )
        target = candidates[0]
        start = time.perf_counter()
        payload = {"text": req.text, "voice": req.voice, "speed": req.speed}
        if req.lang:
            payload["lang"] = req.lang
        if req.emo_text:
            payload["use_emo_text"] = True
            payload["emo_text"] = req.emo_text
        result = await target.service.invoke(payload)
        duration = time.perf_counter() - start
        metrics.inc("mp:request_total", 1, modality="tts", provider=target.spec.provider, status="ok")
        metrics.observe("mp:request_latency_seconds", duration, modality="tts")
        logger.info(
            "inference.invoke",
            extra={
                "event": "inference.invoke",
                "attrs": {
                    "model": target.id,
                    "modality": "tts",
                    "provider": target.spec.provider,
                    "duration_ms": round(duration * 1000, 2),
                },
                "genAi": {
                    "gen_ai.system": "modelport",
                    "gen_ai.operation.name": "synthesize",
                    "gen_ai.request.model": target.id,
                    "gen_ai.usage.input_tokens": len(req.text),
                },
            },
        )
        return result

    @app.post("/v1/chat/completions")
    async def chatCompletions(req: ChatRequest):
        target = berth.get(req.model)
        if target is None:
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail=f"model '{req.model}' not found",
                metadata={"model": req.model},
            )
        result = await target.service.invoke(
            {
                "messages": req.messages,
                "max_tokens": req.max_tokens,
                "temperature": req.temperature,
            }
        )
        content = result.get("content", "")
        if req.stream:
            async def eventStream():
                chunk = {
                    "id": "chatcmpl_1",
                    "object": "chat.completion.chunk",
                    "model": req.model,
                    "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": None}],
                }
                yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(eventStream(), media_type="text/event-stream")
        return {
            "id": "chatcmpl_1",
            "object": "chat.completion",
            "model": req.model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": result.get("finish_reason", "stop"),
                }
            ],
            "usage": result.get("usage", {}),
        }

    @app.post("/v1/models/{berth_id}/invoke")
    async def invoke_model(berth_id: str, payload: dict):
        target = berth.get(berth_id)
        if target is None:
            raise ModelPortError(
                "BERTH_NOT_FOUND",
                detail=f"unknown berth: {berth_id}",
                metadata={"berthId": berth_id},
            )
        start = time.perf_counter()
        result = await target.service.invoke(payload)
        duration = time.perf_counter() - start
        metrics.inc(
            "mp:request_total",
            1,
            modality=target.spec.modality,
            provider=target.spec.provider,
            status="ok",
        )
        metrics.observe("mp:request_latency_seconds", duration, modality=target.spec.modality)
        logger.info(
            "inference.invoke",
            extra={
                "event": "inference.invoke",
                "attrs": {
                    "model": target.id,
                    "modality": target.spec.modality,
                    "provider": target.spec.provider,
                    "duration_ms": round(duration * 1000, 2),
                },
                "genAi": {
                    "gen_ai.system": "modelport",
                    "gen_ai.operation.name": "invoke",
                    "gen_ai.request.model": target.id,
                },
            },
        )
        return result

    return app


__all__ = ["create_app"]