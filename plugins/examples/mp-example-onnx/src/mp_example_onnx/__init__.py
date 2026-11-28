"""ONNX demo provider: runs a real tiny model through the ModelPort framework.

This is a reference implementation showing how to wire a concrete runtime
(ONNX Runtime) into a provider. It is not tied to any production modality;
it simply loads an ONNX model from ``config.model_path`` and runs inference.

Example model: MNIST (mnist-12.onnx), input shape [1, 1, 28, 28].
"""

from __future__ import annotations

from typing import Any

import numpy as np
import onnxruntime as ort
from mp_kernel import Plugin
from mp_kernel.errors import ModelPortError
from mp_runtime.base import resolveModelPath
from mp_seams.model import ModelService


class OnnxDemoProvider(ModelService):
    modality = "demo"

    async def load(self) -> None:
        engine = self.spec.config.get("engine", "onnxruntime")
        if engine != "onnxruntime":
            raise ModelPortError(
                "ENGINE_UNSUPPORTED",
                detail=f"unsupported engine: {engine}",
                metadata={"engine": engine, "supported": ["onnxruntime"], "berthId": self.spec.id},
            )
        modelPath = self.spec.config.get("model_path")
        if not modelPath:
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail="config.model_path is required",
                metadata={"berthId": self.spec.id},
            )
        resolved = resolveModelPath(modelPath)
        if not resolved.exists():
            raise ModelPortError(
                "MODEL_NOT_FOUND",
                detail=f"model file not found: {resolved}",
                metadata={"modelPath": str(resolved), "berthId": self.spec.id},
            )
        self.session = ort.InferenceSession(str(resolved), providers=["CPUExecutionProvider"])
        self.inputName = self.session.get_inputs()[0].name
        await super().load()

    async def unload(self) -> None:
        self.session = None
        await super().unload()

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.session is None:
            raise RuntimeError("model not loaded")

        raw = payload.get("input")
        if raw is None:
            array = np.random.rand(1, 1, 28, 28).astype(np.float32)
        else:
            array = np.array(raw, dtype=np.float32)

        outputs = self.session.run(None, {self.inputName: array})
        logits = np.asarray(outputs[0])
        label = int(np.argmax(logits, axis=-1).reshape(-1)[0])
        return {"label": label, "scores": logits.reshape(-1).tolist()}


class OnnxExampleProviderPlugin(Plugin):
    name = "mp-example-onnx"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("onnx-demo", lambda context, spec: OnnxDemoProvider(context, spec))


__all__ = ["OnnxDemoProvider", "OnnxExampleProviderPlugin"]