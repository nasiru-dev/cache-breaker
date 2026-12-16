"""MOCK Gemini model for testing the Gemini loop without a key. NOT real results.

Mimics client.models.generate_content: follows the scripted tool plan in
conversation.SCRIPT and SIMULATES Gemini implicit prefix caching (tools, then
system_instruction, then contents; cacheable from GEMINI_MIN_CACHE tokens).
Creates a gen_ai.chat span shaped like Sentry's GoogleGenAIIntegration spans
(provider gcp.gemini, usage incl. cache_read only when > 0) so the span checks
can run offline.
"""

from __future__ import annotations

import json
import uuid

import sentry_sdk

from .conversation import SCRIPT
from .mock_model import PrefixCacheSim, _tokens

GEMINI_MIN_CACHE = 4096


class _FC:
    def __init__(self, name, args):
        self.name = name
        self.args = args
        self.id = f"mockfc_{uuid.uuid4().hex[:8]}"


class _Part:
    def __init__(self, text=None, function_call=None, function_response=None, thought=False):
        self.text = text
        self.function_call = function_call
        self.function_response = function_response
        self.thought = thought

    def dump(self):
        if self.function_call:
            return {"function_call": {"name": self.function_call.name, "args": self.function_call.args}}
        if self.function_response:
            return {"function_response": self.function_response.name}
        return {"text": self.text}


class _Content:
    def __init__(self, role, parts):
        self.role = role
        self.parts = parts


class _Cand:
    def __init__(self, content):
        self.content = content


class _Usage:
    def __init__(self, prompt, cached, out):
        self.prompt_token_count = prompt
        self.tool_use_prompt_token_count = 0
        self.cached_content_token_count = cached
        self.candidates_token_count = out
        self.thoughts_token_count = 0
        self.total_token_count = prompt + out


class _Resp:
    def __init__(self, content, usage):
        self.candidates = [_Cand(content)]
        self.usage_metadata = usage
        self.response_id = f"mockgemini_{uuid.uuid4().hex[:12]}"


def _plan_for(user_text: str):
    for turn in SCRIPT:
        if user_text.startswith(turn["user"]):
            return turn["mock_tools"]
    return []


class MockGeminiModels:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.cache = PrefixCacheSim(min_cache=GEMINI_MIN_CACHE)

    def generate_content(self, model, contents, config):
        sys_txt = config.system_instruction if isinstance(config.system_instruction, str) else str(config.system_instruction)
        tools = json.dumps([d.model_dump(exclude_none=True) for t in (config.tools or []) for d in (t.function_declarations or [])], sort_keys=True, default=str)
        serial = [c.model_dump(exclude_none=True) if hasattr(c, "model_dump") else {"role": c.role, "parts": [p.dump() for p in c.parts]} for c in contents]
        prompt = tools + "\n" + sys_txt + "\n" + json.dumps(serial, sort_keys=True, default=str)
        toks = _tokens(prompt)
        cached, _written = self.cache.lookup_and_store(toks)

        # latest user text and whether tools already ran after it
        last_user = None
        for i, c in enumerate(contents):
            if c.role == "user" and any(getattr(p, "text", None) for p in (c.parts or [])):
                last_user = i
        text = " ".join(p.text for p in contents[last_user].parts if getattr(p, "text", None)) if last_user is not None else ""
        tools_ran = any(getattr(p, "function_response", None) for c in contents[last_user + 1:] for p in (c.parts or [])) if last_user is not None else False
        plan = _plan_for(text)
        if plan and not tools_ran:
            parts = [_Part(function_call=_FC(n, a)) for n, a in plan]
            out_text = ""
        else:
            out_text = "[MOCK] Here is what I found for: " + text[:80]
            parts = [_Part(text=out_text)]
        out_tokens = max(len(_tokens(out_text)), 12 * len(parts))

        with sentry_sdk.start_span(
            name=f"chat mock/{model}",
            attributes={
                "sentry.op": "gen_ai.chat",
                "gen_ai.operation.name": "chat",
                "gen_ai.provider.name": "gcp.gemini",
                "gen_ai.request.model": f"mock/{model}",
                "gen_ai.system_instructions": json.dumps([{"type": "text", "content": sys_txt}]),
            },
        ) as span:
            span.set_attribute("gen_ai.usage.input_tokens", len(toks))
            span.set_attribute("gen_ai.usage.output_tokens", out_tokens)
            if cached:  # the real integration only sets cache_read when it is non-zero
                span.set_attribute("gen_ai.usage.cache_read.input_tokens", cached)
        return _Resp(_Content("model", parts), _Usage(len(toks), cached, out_tokens))
