"""Per-session run context shared by the tools, hooks and runner."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    turn: int
    name: str
    args: dict
    ok: bool
    error: str | None


@dataclass
class ModelCall:
    turn: int
    call_idx: int
    response_id: str | None
    input_tokens: int
    cached_tokens: int
    cache_write_tokens: int
    output_tokens: int
    latency_ms: float
    reasoning_tokens: int = 0
    retries_429: int = 0
    retries_transient: int = 0
    retry_wait_s: float = 0.0


@dataclass
class SessionContext:
    session_id: str
    variant: str
    turn: int = 0
    request_id: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    model_calls: list[ModelCall] = field(default_factory=list)
    _llm_started: float | None = None
    _last_retries: dict = field(default_factory=dict)

    def record_tool(self, name: str, args: dict, ok: bool, error: str | None) -> None:
        self.tool_calls.append(ToolCall(self.turn, name, args, ok, error))

    def llm_start(self) -> None:
        self._llm_started = time.perf_counter()

    def llm_end(self, response) -> None:
        started = self._llm_started or time.perf_counter()
        self._llm_started = None
        u = response.usage
        cached = written = 0
        details = getattr(u, "input_tokens_details", None)
        if details is not None:
            cached = getattr(details, "cached_tokens", 0) or 0
            written = getattr(details, "cache_write_tokens", 0) or 0
        n = sum(1 for c in self.model_calls if c.turn == self.turn)
        self.model_calls.append(ModelCall(
            turn=self.turn,
            call_idx=n,
            response_id=getattr(response, "response_id", None),
            input_tokens=u.input_tokens,
            cached_tokens=cached,
            cache_write_tokens=written,
            output_tokens=u.output_tokens,
            latency_ms=(time.perf_counter() - started) * 1000.0,
        ))
