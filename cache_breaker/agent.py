"""Builds the Kestrel Cycles support agent in two variants.

BASELINE: a per-request header (timestamp with seconds + request UUID) is rendered at
          the TOP of the system instructions. Every request therefore has a unique
          first line, so OpenAI's prefix cache can never match. Nothing errors.
FIXED:    the system instructions are the static handbook, byte-identical on every
          request. The same dynamic context is appended to the END of the user
          message instead, so tools + handbook + earlier turns form a stable prefix.

Everything else (model, temperature, tools, prompt_cache_key, script) is identical.
"""

from __future__ import annotations

from datetime import datetime, timezone

from agents import Agent, ModelSettings, RunContextWrapper

from .context import SessionContext
from .handbook import HANDBOOK
from .tools import ALL_TOOLS

AGENT_NAME = "Kestrel Support Agent"
VARIANTS = ("baseline", "fixed")

# Same explicit cache-routing key for both variants (the Agents SDK would otherwise
# generate its own per run). Keeping it constant means the variants differ ONLY in
# where the dynamic context sits.
PROMPT_CACHE_KEY = "kestrel-support-handbook-v7"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def request_header(ctx: SessionContext) -> str:
    return f"Current time: {now_iso()} | request_id: {ctx.request_id}"


def _baseline_instructions(ctx: RunContextWrapper[SessionContext], agent: Agent) -> str:
    # The anti-pattern: dynamic data first, static handbook after it.
    return request_header(ctx.context) + "\n\n" + HANDBOOK


def build_user_message(variant: str, text: str, ctx: SessionContext) -> str:
    if variant == "fixed":
        return f"{text}\n\n<request_context>\n{request_header(ctx)}\n</request_context>"
    return text


def build_agent(variant: str, model, temperature: float) -> Agent[SessionContext]:
    if variant not in VARIANTS:
        raise ValueError(f"variant must be one of {VARIANTS}")
    instructions = _baseline_instructions if variant == "baseline" else HANDBOOK
    return Agent[SessionContext](
        name=AGENT_NAME,
        instructions=instructions,
        tools=ALL_TOOLS,
        model=model,
        model_settings=ModelSettings(
            temperature=temperature,
            extra_args={"prompt_cache_key": PROMPT_CACHE_KEY},
        ),
    )
