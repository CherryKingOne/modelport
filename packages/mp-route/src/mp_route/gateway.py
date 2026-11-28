"""ModelPort route: the unified outbound API (FastAPI application factory)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from mp_berth.manager import BerthManager
from mp_seams.model import ModelSpec
from pydantic import BaseModel


class DockRequest(BaseModel):
    id: str
    modality: str
    provider: str
    version: str = "latest"
    config: dict[str, Any] = {}


class TTSRequestModel(BaseModel):
    text: str
    voice: str | None = None
    speed: float = 1.0
    berth_id: str | None = None


def create_app(ctx) -> FastAPI:
    app = FastAPI(title="ModelPort", version="0.1.0")
    berth: BerthManager = ctx.get("berth")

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

    @app.post("/v1/berths")
    async def dock(req: DockRequest):
        spec = ModelSpec(
            id=req.id,
            modality=req.modality,
            provider=req.provider,
            version=req.version,
            config=req.config,
        )
        try:
            berth_obj = await berth.dock(spec)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        return {"id": berth_obj.id, "status": berth_obj.status}

    @app.delete("/v1/berths/{berth_id}")
    async def depart(berth_id: str):
        try:
            await berth.depart(berth_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        return {"id": berth_id, "status": "departed"}

    @app.post("/v1/tts/synthesize")
    async def tts_synthesize(req: TTSRequestModel):
        candidates = berth.find_by_modality("tts")
        if req.berth_id:
            candidates = [b for b in candidates if b.id == req.berth_id]
        if not candidates:
            raise HTTPException(status_code=404, detail="no tts berth available")
        result = await candidates[0].service.invoke(
            {"text": req.text, "voice": req.voice, "speed": req.speed}
        )
        return result

    @app.post("/v1/models/{berth_id}/invoke")
    async def invoke_model(berth_id: str, payload: dict):
        target = berth.get(berth_id)
        if target is None:
            raise HTTPException(status_code=404, detail=f"unknown berth: {berth_id}")
        return await target.service.invoke(payload)

    return app


__all__ = ["create_app"]