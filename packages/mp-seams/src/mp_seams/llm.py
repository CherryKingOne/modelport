"""LLM capability seam (OpenAI chat-completions shaped)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from mp_seams.model import ModelService


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class LLMRequest:
    messages: list[ChatMessage]
    model: str | None = None
    temperature: float = 0.7
    max_tokens: int | None = None
    stream: bool = False


@dataclass
class LLMResult:
    content: str
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)


class LLMProvider(ModelService):
    modality = "llm"

    async def chat(self, req: LLMRequest) -> LLMResult:  # pragma: no cover
        raise NotImplementedError

    async def invoke(self, payload: dict[str, Any]) -> dict[str, Any]:
        req = LLMRequest(
            messages=[ChatMessage(**m) for m in payload.get("messages", [])],
            model=payload.get("model"),
            temperature=float(payload.get("temperature", 0.7)),
            max_tokens=payload.get("max_tokens"),
            stream=bool(payload.get("stream", False)),
        )
        result = await self.chat(req)
        return {
            "content": result.content,
            "finish_reason": result.finish_reason,
            "usage": result.usage,
        }