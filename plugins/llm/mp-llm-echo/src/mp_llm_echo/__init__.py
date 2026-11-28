"""Echo LLM provider: a fake chat backend for testing the chat pipeline."""

from __future__ import annotations

from mp_kernel import Plugin
from mp_seams.llm import LLMProvider, LLMRequest, LLMResult


class EchoLLM(LLMProvider):
    async def chat(self, req: LLMRequest) -> LLMResult:
        last = req.messages[-1].content if req.messages else ""
        content = f"echo: {last}"
        return LLMResult(
            content=content,
            finish_reason="stop",
            usage={"prompt_tokens": len(last), "completion_tokens": len(content)},
        )


class EchoLLMProviderPlugin(Plugin):
    name = "mp-llm-echo"

    def apply(self, ctx, config):
        berth = ctx.get("berth")
        berth.register_factory("echo-llm", lambda context, spec: EchoLLM(context, spec))


__all__ = ["EchoLLM", "EchoLLMProviderPlugin"]