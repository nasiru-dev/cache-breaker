"""MOCK model for testing the harness without API keys. NOT real results.

It implements the Agents SDK Model interface, follows the scripted tool plan in
conversation.SCRIPT, and SIMULATES OpenAI prefix caching so the pipeline can be
exercised end to end:
  * the prompt is serialised in API order: tools, then instructions, then input;
  * tokens are counted with tiktoken (o200k_base) when available, else len/4;
  * a prefix is cacheable from 1,024 tokens in 128-token steps, and a later request
    gets cache hits for the longest previously seen prefix.
Latency is simulated too. Every number it produces is synthetic.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import uuid
from typing import Any

from agents import Model, ModelResponse, Usage
from agents.usage import InputTokensDetails, OutputTokensDetails
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from .conversation import SCRIPT

try:
    import tiktoken

    _ENC = tiktoken.get_encoding("o200k_base")

    def _tokens(text: str) -> list[int]:
        return _ENC.encode(text)
except Exception:  # pragma: no cover
    def _tokens(text: str) -> list[int]:
        return [ord(c) for c in text[::4]]

MIN_CACHE = 1024
STEP = 128


class PrefixCacheSim:
    def __init__(self, min_cache: int = MIN_CACHE) -> None:
        self.seen: set[str] = set()
        self.min_cache = min_cache

    @staticmethod
    def _h(tokens: list[int]) -> str:
        return hashlib.sha1(json.dumps(tokens).encode()).hexdigest()

    def lookup_and_store(self, tokens: list[int]) -> tuple[int, int]:
        """Returns (cached_tokens, cache_write_tokens)."""
        cached = 0
        for n in range(self.min_cache, len(tokens) + 1, STEP):
            if self._h(tokens[:n]) in self.seen:
                cached = n
            else:
                break
        written = 0
        for n in range(self.min_cache, len(tokens) + 1, STEP):
            h = self._h(tokens[:n])
            if h not in self.seen:
                self.seen.add(h)
                written = n - cached
        return cached, written


_CACHE = PrefixCacheSim()  # process-wide, like OpenAI's cache is org-wide


def _plan_for(user_text: str) -> list[tuple[str, dict]]:
    for turn in SCRIPT:
        if user_text.startswith(turn["user"]):
            return turn["mock_tools"]
    return []


def _item_get(item: Any, key: str) -> Any:
    return item.get(key) if isinstance(item, dict) else getattr(item, key, None)


class MockModel(Model):
    def __init__(self, model_name: str, seed: int = 0) -> None:
        self.model_name = model_name
        # Shown by the Sentry integration as gen_ai.request.model / span name "chat mock/...",
        # so mock spans can never be confused with real model calls.
        self.model = f"mock/{model_name}"
        self.rng = random.Random(seed)

    def _serialise(self, system_instructions, input, tools) -> str:
        tool_defs = [
            {"name": t.name, "description": getattr(t, "description", ""), "parameters": getattr(t, "params_json_schema", {})}
            for t in tools
        ]
        items = [input] if isinstance(input, str) else [i if isinstance(i, dict) else i.model_dump() for i in input]
        return json.dumps(tool_defs, sort_keys=True) + "\n" + (system_instructions or "") + "\n" + json.dumps(items, sort_keys=True, default=str)

    async def get_response(self, system_instructions, input, model_settings, tools, output_schema, handoffs, tracing,
                           *, previous_response_id=None, conversation_id=None, prompt=None, **kwargs) -> ModelResponse:
        items = [{"role": "user", "content": input}] if isinstance(input, str) else list(input)
        last_user_idx = max(i for i, it in enumerate(items) if _item_get(it, "role") == "user")
        user_content = _item_get(items[last_user_idx], "content")
        if isinstance(user_content, list):
            user_content = " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in user_content)
        tools_ran = any(_item_get(it, "type") == "function_call_output" for it in items[last_user_idx + 1:])
        plan = _plan_for(user_content or "")

        prompt_tokens = _tokens(self._serialise(system_instructions, input, tools))
        cached, written = _CACHE.lookup_and_store(prompt_tokens)

        output: list[Any] = []
        if plan and not tools_ran:
            for name, args in plan:
                output.append(ResponseFunctionToolCall(
                    type="function_call", id=f"fc_{uuid.uuid4().hex[:12]}", call_id=f"call_{uuid.uuid4().hex[:12]}",
                    name=name, arguments=json.dumps(args), status="completed"))
            text_out = ""
        else:
            text_out = "[MOCK] Thanks for your patience. Here is what I found: " + (user_content or "")[:80]
            output.append(ResponseOutputMessage(
                type="message", id=f"msg_{uuid.uuid4().hex[:12]}", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text=text_out, annotations=[])]))
        out_tokens = max(len(_tokens(text_out)), 12 * len(output))

        # Simulated latency: base + per uncached token; cached tokens are ~free.
        await asyncio.sleep(0.02 + (len(prompt_tokens) - cached) * 0.00001 + self.rng.random() * 0.01)

        usage = Usage(
            requests=1,
            input_tokens=len(prompt_tokens),
            input_tokens_details=InputTokensDetails(cached_tokens=cached, cache_write_tokens=written),
            output_tokens=out_tokens,
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
            total_tokens=len(prompt_tokens) + out_tokens,
        )
        return ModelResponse(output=output, usage=usage, response_id=f"mockresp_{uuid.uuid4().hex[:16]}")

    def __str__(self) -> str:
        return self.model

    def stream_response(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError("MockModel does not stream")
