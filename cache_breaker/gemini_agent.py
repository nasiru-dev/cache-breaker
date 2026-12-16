"""Gemini provider: a small custom agent loop on the google-genai SDK.

Sentry's GoogleGenAIIntegration automatically creates the gen_ai.chat span for each
client.models.generate_content call (prompts, tool definitions, model, usage incl.
cached_content_token_count). This loop adds, per Sentry's manual instrumentation
guide:
  * one gen_ai.invoke_agent span per user turn (parent of the chat/tool spans),
  * one gen_ai.execute_tool span per tool execution (automatic function calling is
    disabled so the loop, not the SDK, runs the tools).

Prompt layout (Gemini serialises tools, then system_instruction, then contents):
  BASELINE: system_instruction = "Current time: ... | request_id: ..." + handbook
  FIXED:    system_instruction = handbook (byte-identical every call); the same
            dynamic context is appended to the end of the user message.
"""

from __future__ import annotations

import json
import os
import random
import time
from typing import Any

import sentry_sdk

from .agent import AGENT_NAME, request_header
from .context import SessionContext
from .handbook import HANDBOOK
from .tools import TOOL_DECLARATIONS, run_tool

PROVIDER = "gemini"
MAX_TOOL_ROUNDS = 6
REQUEST_TIMEOUT_MS = int(os.environ.get("CB_GEMINI_TIMEOUT_MS", "120000"))  # hard per-request timeout
MAX_BACKOFF_S = 60.0          # never sleep longer than this between retries
DAILY_QUOTA_WAIT_S = 300.0    # a server retryDelay above this means a daily quota: stop instead of sleeping


def system_instruction(variant: str, ctx: SessionContext) -> str:
    if variant == "baseline":
        return request_header(ctx) + "\n\n" + HANDBOOK
    return HANDBOOK


def user_text(variant: str, text: str, ctx: SessionContext) -> str:
    if variant == "fixed":
        return f"{text}\n\n<request_context>\n{request_header(ctx)}\n</request_context>"
    return text


_TRANSIENT_NAMES = ("RemoteProtocolError", "ConnectError", "ReadError", "ReadTimeout", "ConnectTimeout",
                   "WriteError", "PoolTimeout", "RemoteDisconnected", "ConnectionResetError")


def _is_transient(e: Exception) -> bool:
    if isinstance(e, (ConnectionError, TimeoutError)):
        return True
    if type(e).__name__ in _TRANSIENT_NAMES:
        return True
    code = getattr(e, "code", None)
    return isinstance(code, int) and code in (500, 502, 503, 504)


class RateLimitStats:
    def __init__(self) -> None:
        self.retries_429 = 0
        self.wait_s_429 = 0.0
        self.transient_retries = 0
        self.requests = 0
        self.wait_s_transient = 0.0
        self.pacing_wait_s = 0.0
        self.events: list[dict] = []


def _is_rate_limit(e: Exception) -> bool:
    return getattr(e, "code", None) == 429 or "429" in str(e)[:80] or "RESOURCE_EXHAUSTED" in str(e)


def _quota_violation(e: Exception) -> str | None:
    """Returns the quotaId of a 429 (e.g. GenerateRequestsPerDayPerProjectPerModel-FreeTier)."""
    details = getattr(e, "details", None)
    try:
        err = details.get("error", details) if isinstance(details, dict) else {}
        for d in err.get("details", []) or []:
            for v in d.get("violations", []) or []:
                if v.get("quotaId"):
                    return v["quotaId"]
    except Exception:
        pass
    return None


class DailyQuotaExhausted(SystemExit):
    pass


def _retry_delay_from_error(e: Exception) -> float | None:
    details = getattr(e, "details", None)
    try:
        err = details.get("error", details) if isinstance(details, dict) else {}
        for d in err.get("details", []) or []:
            rd = d.get("retryDelay")
            if isinstance(rd, str) and rd.endswith("s"):
                return float(rd[:-1])
    except Exception:
        pass
    return None


class GeminiRunner:
    """Holds the client and drives one conversation."""

    def __init__(self, model: str, temperature: float, mock: bool = False, max_retries: int = 5,
                 thinking_level: str | None = None, pace_s: float = 0.0) -> None:
        self.model = model
        self.temperature = temperature
        self.thinking_level = thinking_level
        self.mock = mock
        self.max_retries = max_retries
        self.stats = RateLimitStats()
        self.pace_s = pace_s
        self._last_start = 0.0
        self.last_call_retries = {}
        if mock:
            from .gemini_mock import MockGeminiModels
            self.models = MockGeminiModels(model)
        else:
            from google import genai
            from google.genai import types
            from .envfile import load_dotenv
            if not os.environ.get("GEMINI_API_KEY"):
                load_dotenv()
            key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
            if not key:
                raise SystemExit("GEMINI_API_KEY is not set (use --mock to test without keys)")
            # Hard per-request timeout (ms) and no hidden SDK retries: every retry goes through
            # _generate below, which caps the wait and logs it to stdout.
            self.client = genai.Client(api_key=key, http_options=types.HttpOptions(
                timeout=REQUEST_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)))
            self.models = self.client.models

    def _config(self, variant: str, ctx: SessionContext):
        from google.genai import types
        return types.GenerateContentConfig(
            system_instruction=system_instruction(variant, ctx),
            temperature=self.temperature,
            tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**d) for d in TOOL_DECLARATIONS])],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=self.thinking_level) if self.thinking_level else None,
        )

    def _generate(self, contents: list, config, ctx: SessionContext):
        """One model call with pacing, a hard timeout and capped, logged retries.

        Returns (response, latency_ms of the successful attempt only). Retry waits and pacing waits are
        never included in latency; they are recorded in self.last_call_retries / self.stats instead."""
        attempt = 0
        n_transient = n_429 = 0
        wait_total = 0.0
        while True:
            if self.pace_s and not self.mock:
                gap = self._last_start + self.pace_s - time.monotonic()
                if gap > 0:
                    self.stats.pacing_wait_s += gap
                    time.sleep(gap)
            self._last_start = time.monotonic()
            t0 = time.perf_counter()
            self.stats.requests += 1
            print(f"  [call] {ctx.variant} turn {ctx.turn} {self.model} request #{self.stats.requests}"
                  f"{' (attempt ' + str(attempt + 1) + ')' if attempt else ''}", flush=True)
            try:
                resp = self.models.generate_content(model=self.model, contents=contents, config=config)
                dt = (time.perf_counter() - t0) * 1000.0
                u = getattr(resp, "usage_metadata", None)
                print(f"  [ok]   {dt/1000:.1f}s in={getattr(u, 'prompt_token_count', None)} "
                      f"cached={getattr(u, 'cached_content_token_count', None)} out={getattr(u, 'candidates_token_count', None)}", flush=True)
                self.last_call_retries = {"retries_transient": n_transient, "retries_429": n_429,
                                          "retry_wait_s": round(wait_total, 1)}
                return resp, dt
            except Exception as e:  # noqa: BLE001
                failed_after = time.perf_counter() - t0
                if _is_transient(e) and not _is_rate_limit(e) and attempt < self.max_retries:
                    delay = min(MAX_BACKOFF_S, (2 ** attempt) * 2.0) + random.uniform(0, 1.0)
                    attempt += 1
                    n_transient += 1
                    wait_total += delay
                    self.stats.transient_retries += 1
                    self.stats.wait_s_transient += delay
                    self.stats.events.append({"session_id": ctx.session_id, "variant": ctx.variant, "turn": ctx.turn,
                                              "attempt": attempt, "wait_s": round(delay, 1), "kind": "transient",
                                              "failed_after_s": round(failed_after, 2),
                                              "error": f"{type(e).__name__}: {str(e)[:200]}"})
                    print(f"  [transient] {type(e).__name__} after {failed_after:.1f}s: {str(e)[:120]}; "
                          f"retry {attempt}/{self.max_retries} in {delay:.1f}s", flush=True)
                    time.sleep(delay)
                    continue
                if _is_rate_limit(e):
                    quota = _quota_violation(e)
                    server_delay = _retry_delay_from_error(e)
                    daily = (quota is not None and "PerDay" in quota) or (server_delay or 0) > DAILY_QUOTA_WAIT_S
                    self.stats.events.append({"session_id": ctx.session_id, "variant": ctx.variant, "turn": ctx.turn,
                                              "attempt": attempt + 1, "kind": "429", "quota_id": quota,
                                              "server_retry_delay_s": server_delay, "error": str(e)[:400]})
                    if daily:
                        print(f"  [429] daily quota exhausted for {self.model} (quota: {quota}, "
                              f"server retry delay {server_delay}s). Stopping; retrying cannot help today.", flush=True)
                        raise DailyQuotaExhausted(2) from e
                    if attempt >= self.max_retries:
                        print(f"  [429] rate limited; giving up after {attempt} retries", flush=True)
                        raise
                    delay = min(MAX_BACKOFF_S, server_delay or (2 ** attempt) * 5.0) + random.uniform(0, 1.0)
                    attempt += 1
                    n_429 += 1
                    wait_total += delay
                    self.stats.retries_429 += 1
                    self.stats.wait_s_429 += delay
                    print(f"  [429] rate limited (quota: {quota}); retry {attempt}/{self.max_retries} in {delay:.1f}s", flush=True)
                    time.sleep(delay)
                    continue
                print(f"  [error] {type(e).__name__} after {failed_after:.1f}s, not retrying: {str(e)[:200]}", flush=True)
                raise

    def run_turn(self, variant: str, history: list, text: str, ctx: SessionContext) -> tuple[list, str]:
        """Runs one user turn (model calls + tool executions). Returns (new history, final text)."""
        from google.genai import types

        contents = list(history) + [types.Content(role="user", parts=[types.Part(text=user_text(variant, text, ctx))])]
        final_text = ""
        with sentry_sdk.start_span(
            name=f"invoke_agent {AGENT_NAME}",
            attributes={
                "sentry.op": "gen_ai.invoke_agent",
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.provider.name": "gcp.gemini",
                "gen_ai.agent.name": AGENT_NAME,
                "gen_ai.request.model": self.model,
                "gen_ai.conversation.id": ctx.session_id,
                "cache_breaker.variant": variant,
                "cache_breaker.turn": ctx.turn,
                "cache_breaker.mock": self.mock,
            },
        ) as agent_span:
            for _ in range(MAX_TOOL_ROUNDS + 1):
                config = self._config(variant, ctx)
                n_before = len(ctx.model_calls)
                resp, latency_ms = self._generate(contents, config, ctx)
                ctx._last_retries = dict(self.last_call_retries)
                self._record_usage(resp, latency_ms, ctx)
                cand = resp.candidates[0] if resp.candidates else None
                parts = list(cand.content.parts or []) if cand and cand.content else []
                # Append the model turn verbatim (keeps thought signatures).
                if cand and cand.content:
                    contents.append(cand.content)
                fcalls = [p.function_call for p in parts if getattr(p, "function_call", None)]
                if not fcalls:
                    final_text = "".join(p.text for p in parts if getattr(p, "text", None) and not getattr(p, "thought", False))
                    break
                tool_parts = []
                for fc in fcalls:
                    args = dict(fc.args or {})
                    with sentry_sdk.start_span(
                        name=f"execute_tool {fc.name}",
                        attributes={
                            "sentry.op": "gen_ai.execute_tool",
                            "gen_ai.operation.name": "execute_tool",
                            "gen_ai.tool.name": fc.name,
                            "gen_ai.tool.type": "function",
                            "gen_ai.agent.name": AGENT_NAME,
                            "gen_ai.conversation.id": ctx.session_id,
                            "gen_ai.tool.call.arguments": json.dumps(args),
                        },
                    ) as tool_span:
                        result, ok = run_tool(ctx, fc.name, args)
                        tool_span.set_attribute("gen_ai.tool.call.result", result)
                        if not ok:
                            tool_span.status = "error"
                            tool_span.set_attribute("error.type", "ToolError")
                    try:
                        payload = json.loads(result)
                        if not isinstance(payload, dict):
                            payload = {"result": payload}
                    except Exception:
                        payload = {"result": result}
                    tool_parts.append(types.Part(function_response=types.FunctionResponse(
                        name=fc.name, response=payload, id=getattr(fc, "id", None))))
                contents.append(types.Content(role="user", parts=tool_parts))
            agent_span.set_attribute("gen_ai.response.model", self.model)
        return contents, final_text

    @staticmethod
    def _record_usage(resp, latency_ms: float, ctx: SessionContext) -> None:
        u = getattr(resp, "usage_metadata", None)
        g = lambda k: (getattr(u, k, 0) or 0) if u is not None else 0
        inp = g("prompt_token_count") + g("tool_use_prompt_token_count")
        cached = g("cached_content_token_count")
        out = g("candidates_token_count") + g("thoughts_token_count")
        n = sum(1 for c in ctx.model_calls if c.turn == ctx.turn)
        from .context import ModelCall
        ctx.model_calls.append(ModelCall(
            turn=ctx.turn, call_idx=n, response_id=getattr(resp, "response_id", None),
            input_tokens=inp, cached_tokens=cached, cache_write_tokens=0, output_tokens=out,
            latency_ms=latency_ms, reasoning_tokens=g("thoughts_token_count"),
            **getattr(ctx, "_last_retries", {}),
        ))
