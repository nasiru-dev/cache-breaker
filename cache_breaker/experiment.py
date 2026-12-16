"""Experiment runner: N sessions x 8 scripted turns per variant.

Usage:
  python -m cache_breaker.experiment --mock                      # no keys needed (MOCK data)
  python -m cache_breaker.experiment --sessions 1                # real smoke run
  python -m cache_breaker.experiment --sessions 10               # full experiment

Writes to results/<real|mock>/<run_id>/: calls.csv, turns.csv, sessions.csv,
results.json, run_meta.json (+ sentry_envelopes_<variant>.jsonl in local Sentry mode).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import platform
import sys
import time
import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import sentry_sdk
import sentry_sdk.ai
from agents import RunConfig, RunContextWrapper, RunHooks, Runner
from sentry_sdk.traces import new_trace

from . import __version__
from .agent import AGENT_NAME, PROMPT_CACHE_KEY, VARIANTS, build_agent, build_user_message
from .context import SessionContext
from .conversation import SCRIPT
from .handbook import HANDBOOK
from .instrumentation import init_sentry
from .pricing import FETCHED_ON, PRICING_SOURCE_URL, GEMINI_PRICING_SOURCE_URL, cost_usd

ROOT = Path(__file__).resolve().parent.parent


class MetricsHooks(RunHooks[SessionContext]):
    """Times every model call and captures its usage straight from the model response."""

    async def on_llm_start(self, context: RunContextWrapper[SessionContext], agent, system_prompt, input_items) -> None:
        context.context.llm_start()

    async def on_llm_end(self, context: RunContextWrapper[SessionContext], agent, response) -> None:
        context.context.llm_end(response)


def count_tokens(text: str) -> int | None:
    try:
        import tiktoken
        return len(tiktoken.get_encoding("o200k_base").encode(text))
    except Exception:
        return None


async def run_session(variant: str, session_idx: int, model_obj, model_name: str, temperature: float, mock: bool) -> dict:
    session_id = f"cb-{variant}-{session_idx:02d}-{uuid.uuid4().hex[:8]}"
    ctx = SessionContext(session_id=session_id, variant=variant)
    agent = build_agent(variant, model_obj, temperature)
    hooks = MetricsHooks()
    turns: list[dict] = []

    new_trace()  # one trace per session
    sentry_sdk.ai.set_conversation_id(session_id)
    sentry_sdk.set_tag("cache_breaker.variant", variant)
    sentry_sdk.set_tag("cache_breaker.mock", str(mock).lower())

    with sentry_sdk.start_span(
        name=f"support_session {variant}",
        attributes={
            "sentry.op": "function",
            "cache_breaker.variant": variant,
            "cache_breaker.session_id": session_id,
            "cache_breaker.mock": mock,
            "gen_ai.request.model": model_name,
        },
    ) as root:
        trace_id = root.trace_id
        history: list = []
        for t, step in enumerate(SCRIPT, start=1):
            ctx.turn = t
            ctx.request_id = str(uuid.uuid4())
            user_msg = build_user_message(variant, step["user"], ctx)
            run_input = history + [{"role": "user", "content": user_msg}]
            n_tools_before = len(ctx.tool_calls)
            t0 = time.perf_counter()
            result = await Runner.run(
                agent, run_input, context=ctx, hooks=hooks,
                run_config=RunConfig(workflow_name="kestrel-support", group_id=session_id),
            )
            latency_ms = (time.perf_counter() - t0) * 1000
            history = result.to_input_list()
            calls = [c for c in ctx.model_calls if c.turn == t]
            tcalls = ctx.tool_calls[n_tools_before:]
            inp = sum(c.input_tokens for c in calls)
            cac = sum(c.cached_tokens for c in calls)
            cwr = sum(c.cache_write_tokens for c in calls)
            out = sum(c.output_tokens for c in calls)
            turns.append({
                "variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
                "turn": t, "request_id": ctx.request_id, "model_calls": len(calls),
                "input_tokens": inp, "cached_tokens": cac, "cache_write_tokens": cwr, "output_tokens": out,
                "cached_ratio": round(cac / inp, 4) if inp else 0.0,
                "latency_ms": round(latency_ms, 1),
                "tool_calls": len(tcalls), "tool_errors": sum(1 for c in tcalls if not c.ok),
                "cost_usd": round(cost_usd(model_name, inp, cac, out), 8),
                "final_output_chars": len(str(result.final_output or "")),
            })
        s_in = sum(x["input_tokens"] for x in turns)
        s_cac = sum(x["cached_tokens"] for x in turns)
        s_cwr = sum(x["cache_write_tokens"] for x in turns)
        s_out = sum(x["output_tokens"] for x in turns)
        s_cost = sum(x["cost_usd"] for x in turns)
        root.set_attributes({
            "cache_breaker.input_tokens": s_in,
            "cache_breaker.cached_tokens": s_cac,
            "cache_breaker.output_tokens": s_out,
            "cache_breaker.cost_usd": round(s_cost, 8),
        })

    calls_rows = []
    for c in ctx.model_calls:
        d = asdict(c)
        d.update({"variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
                  "cached_ratio": round(c.cached_tokens / c.input_tokens, 4) if c.input_tokens else 0.0,
                  "cost_usd": round(cost_usd(model_name, c.input_tokens, c.cached_tokens, c.output_tokens), 8),
                  "latency_ms": round(c.latency_ms, 1)})
        calls_rows.append(d)
    session = {
        "variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
        "turns": len(turns), "model_calls": len(ctx.model_calls),
        "input_tokens": s_in, "cached_tokens": s_cac, "cache_write_tokens": s_cwr, "output_tokens": s_out,
        "cached_ratio": round(s_cac / s_in, 4) if s_in else 0.0,
        "latency_ms": round(sum(x["latency_ms"] for x in turns), 1),
        "tool_calls": len(ctx.tool_calls), "tool_errors": sum(1 for c in ctx.tool_calls if not c.ok),
        "cost_usd": round(s_cost, 8),
    }
    return {"session": session, "turns": turns, "calls": calls_rows,
            "tool_calls": [asdict(tc) | {"session_id": session_id} for tc in ctx.tool_calls]}


async def run_session_gemini(variant: str, session_idx: int, runner, model_name: str, mock: bool, attempt: int = 1) -> dict:
    """Same bookkeeping as run_session, driven by the Gemini custom loop."""
    from .gemini_agent import GeminiRunner, user_text  # noqa: F401

    session_id = f"cb-{variant}-{session_idx:02d}-{uuid.uuid4().hex[:8]}"
    ctx = SessionContext(session_id=session_id, variant=variant)
    turns: list[dict] = []
    retries_before = runner.stats.retries_429

    new_trace()
    sentry_sdk.ai.set_conversation_id(session_id)
    sentry_sdk.set_tag("cache_breaker.variant", variant)
    sentry_sdk.set_tag("cache_breaker.mock", str(mock).lower())
    sentry_sdk.set_tag("cache_breaker.provider", "gemini")

    with sentry_sdk.start_span(
        name=f"support_session {variant}",
        attributes={
            "sentry.op": "function",
            "cache_breaker.variant": variant,
            "cache_breaker.session_id": session_id,
            "cache_breaker.mock": mock,
            "cache_breaker.provider": "gemini",
            "gen_ai.request.model": model_name,
        },
    ) as root:
        trace_id = root.trace_id
        history: list = []
        status, error, stop = "ok", "", False
        try:
            for t, step in enumerate(SCRIPT, start=1):
                ctx.turn = t
                ctx.request_id = str(uuid.uuid4())
                n_tools_before = len(ctx.tool_calls)
                r_before = runner.stats.retries_429
                t0 = time.perf_counter()
                history, final_text = runner.run_turn(variant, history, step["user"], ctx)
                latency_ms = (time.perf_counter() - t0) * 1000
                calls = [c for c in ctx.model_calls if c.turn == t]
                tcalls = ctx.tool_calls[n_tools_before:]
                inp = sum(c.input_tokens for c in calls)
                cac = sum(c.cached_tokens for c in calls)
                out = sum(c.output_tokens for c in calls)
                turns.append({
                    "variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
                    "turn": t, "request_id": ctx.request_id, "model_calls": len(calls),
                    "input_tokens": inp, "cached_tokens": cac, "cache_write_tokens": 0, "output_tokens": out,
                    "reasoning_tokens": sum(c.reasoning_tokens for c in calls),
                    "cached_ratio": round(cac / inp, 4) if inp else 0.0,
                    "latency_ms": round(latency_ms, 1),
                    "retries_429": runner.stats.retries_429 - r_before,
                    "tool_calls": len(tcalls), "tool_errors": sum(1 for c in tcalls if not c.ok),
                    "cost_usd": round(cost_usd(model_name, inp, cac, out), 8),
                    "final_output_chars": len(final_text or ""),
                })
        except KeyboardInterrupt:
            raise
        except BaseException as e:  # record the failed session instead of hiding it
            from .gemini_agent import DailyQuotaExhausted
            status, error = "failed", f"{type(e).__name__}: {str(e)[:300]}"
            stop = isinstance(e, DailyQuotaExhausted)
            root.status = "error"
            root.set_attribute("cache_breaker.session_status", "failed")
            root.set_attribute("cache_breaker.error", error)
            print(f"  [session failed] {variant} {session_idx:02d} attempt {attempt} at turn {ctx.turn}: {error[:160]}", flush=True)
        # from every successful model call, so a failed session still shows what it consumed
        s_in = sum(c.input_tokens for c in ctx.model_calls)
        s_cac = sum(c.cached_tokens for c in ctx.model_calls)
        s_out = sum(c.output_tokens for c in ctx.model_calls)
        s_cost = sum(cost_usd(model_name, c.input_tokens, c.cached_tokens, c.output_tokens) for c in ctx.model_calls)
        root.set_attributes({
            "cache_breaker.input_tokens": s_in,
            "cache_breaker.cached_tokens": s_cac,
            "cache_breaker.output_tokens": s_out,
            "cache_breaker.cost_usd": round(s_cost, 8),
        })

    calls_rows = []
    for c in ctx.model_calls:
        d = asdict(c)
        d.update({"variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
                  "cached_ratio": round(c.cached_tokens / c.input_tokens, 4) if c.input_tokens else 0.0,
                  "cost_usd": round(cost_usd(model_name, c.input_tokens, c.cached_tokens, c.output_tokens), 8),
                  "latency_ms": round(c.latency_ms, 1)})
        calls_rows.append(d)
    session = {
        "variant": variant, "session_idx": session_idx, "session_id": session_id, "trace_id": trace_id,
        "turns": len(turns), "model_calls": len(ctx.model_calls),
        "input_tokens": s_in, "cached_tokens": s_cac, "cache_write_tokens": 0, "output_tokens": s_out,
        "reasoning_tokens": sum(x["reasoning_tokens"] for x in turns),
        "cached_ratio": round(s_cac / s_in, 4) if s_in else 0.0,
        "latency_ms": round(sum(x["latency_ms"] for x in turns), 1),
        "retries_429": runner.stats.retries_429 - retries_before,
        "tool_calls": len(ctx.tool_calls), "tool_errors": sum(1 for c in ctx.tool_calls if not c.ok),
        "cost_usd": round(s_cost, 8),
        "status": status, "attempt": attempt, "failed_at_turn": (ctx.turn if status != "ok" else ""), "error": error,
        "retries_transient": sum(c.retries_transient for c in ctx.model_calls),
        "retry_wait_s": round(sum(c.retry_wait_s for c in ctx.model_calls), 1),
    }
    return {"session": session, "turns": turns, "calls": calls_rows, "stop": stop,
            "tool_calls": [asdict(tc) | {"session_id": session_id} for tc in ctx.tool_calls]}


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


async def main_async(args) -> Path:
    mock = args.mock
    from .envfile import load_dotenv
    load_dotenv()
    provider = args.provider
    model_name = args.model or ("gemini-3.5-flash-lite" if provider == "gemini" else "gpt-4.1-mini")
    gemini_runner = None
    if provider == "gemini":
        from .gemini_agent import GeminiRunner
        gemini_runner = GeminiRunner(model_name, args.temperature, mock=mock, thinking_level=(None if args.thinking_level == "default" else args.thinking_level), pace_s=args.pace_s, max_retries=args.max_retries)
    elif mock:
        from agents import set_tracing_disabled

        from .mock_model import MockModel
        set_tracing_disabled(True)  # no OpenAI trace export for mock runs; Sentry tracing is unaffected
        model_factory = lambda i: MockModel(model_name, seed=i)
    else:
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("OPENAI_API_KEY is not set (use --mock to test without keys)")
        model_factory = lambda i: model_name  # raw model string; Agents SDK uses the Responses API

    variants = list(VARIANTS) if args.variant == "both" else [args.variant]
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-{args.label}" if args.label else "")
    out_dir = ROOT / "results" / ("mock" if mock else "real") / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    sentry_mode = args.sentry or ("local" if mock else "real")
    # Mock traces get their own environments so they can never be mistaken for real data.
    env_for = (lambda v: f"mock-{v}") if mock else (lambda v: v)

    # Interleave variants (B, F, B, F, ...) so time-of-day/load drift hits both equally.
    order = [(v, i) for i in range(args.sessions) for v in variants]
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    results = []
    stopped_early = ""
    current_env = None
    for v, i in order:
        if env_for(v) != current_env:
            # environment is a client option, so re-init when the variant changes.
            if current_env is not None:
                sentry_sdk.flush()
            init_sentry(sentry_mode, env_for(v),
                        capture_path=(out_dir / f"sentry_envelopes_{v}.jsonl") if sentry_mode == "local" else None)
            current_env = env_for(v)
        r = None
        for attempt in (1, 2):
            if provider == "gemini":
                r = await run_session_gemini(v, i, gemini_runner, model_name, mock, attempt=attempt)
            else:
                r = await run_session(v, i, model_factory(i), model_name, args.temperature, mock)
            results.append(r)
            s = r["session"]
            print(f"{'[MOCK] ' if mock else ''}{v:8s} session {i:02d}  status={s.get('status', 'ok')} in={s['input_tokens']:6d} cached={s['cached_tokens']:6d} "
                  f"({s['cached_ratio']*100:5.1f}%) out={s['output_tokens']:5d} tools={s['tool_calls']} err={s['tool_errors']} "
                  f"cost_usd={s['cost_usd']:.5f} trace_id={s['trace_id']}", flush=True)
            if s.get("status", "ok") == "ok" or r.get("stop") or attempt == 2:
                break
            print(f"  session failed; cooling down 60s, then re-running {v} {i:02d} once (both attempts are reported)", flush=True)
            sentry_sdk.flush()
            time.sleep(60)
        (out_dir / "progress.json").write_text(json.dumps([x["session"] for x in results], indent=1))
        if r.get("stop"):
            print("Daily free-tier quota exhausted: stopping the run. Completed sessions are kept.", flush=True)
            stopped_early = "daily quota exhausted"
            break
    sentry_sdk.flush()

    for v in variants:
        vs = [x["session"] for x in results if x["session"]["variant"] == v]
        if not vs:
            continue
        if env_for(v) != current_env and sentry_mode != "off":
            sentry_sdk.flush()  # logs are batched; flush before the client is replaced
            init_sentry(sentry_mode, env_for(v),
                        capture_path=(out_dir / f"sentry_envelopes_{v}.jsonl") if sentry_mode == "local" else None)
            current_env = env_for(v)
        # Sentry Logs summary for this variant (structured attributes, linked to the trace by the SDK).
        sentry_sdk.logger.info(
            "cache_breaker run summary variant={variant} sessions={sessions} mock={mock}",
            attributes={
                "variant": v, "mock": mock, "run_id": run_id, "sessions": len(vs),
                "input_tokens": sum(x["input_tokens"] for x in vs),
                "cached_tokens": sum(x["cached_tokens"] for x in vs),
                "output_tokens": sum(x["output_tokens"] for x in vs),
            },
        )
    sentry_sdk.flush()

    sessions = [r["session"] for r in results]
    for x in sessions:
        for k, d in (("status", "ok"), ("attempt", 1), ("failed_at_turn", ""), ("error", ""), ("retries_transient", 0), ("retry_wait_s", 0.0)):
            x.setdefault(k, d)
    turns = [t for r in results for t in r["turns"]]
    calls = [c for r in results for c in r["calls"]]
    tool_calls = [c for r in results for c in r["tool_calls"]]
    write_csv(out_dir / "sessions.csv", sessions)
    write_csv(out_dir / "turns.csv", turns)
    write_csv(out_dir / "calls.csv", calls)
    meta = {
        "data_kind": "MOCK (simulated model; NOT real results)" if mock else f"REAL ({'Google Gemini' if provider == 'gemini' else 'OpenAI'} API)",
        "provider": provider,
        "thinking_level": (None if args.thinking_level == "default" else args.thinking_level) if provider == "gemini" else None,
        "mock": mock, "run_id": run_id, "started_utc": started,
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model_name, "temperature": args.temperature, "sessions_per_variant": args.sessions,
        "turns_per_session": len(SCRIPT), "variants": variants, "agent_name": AGENT_NAME,
        "prompt_cache_key": PROMPT_CACHE_KEY, "sentry_mode": sentry_mode,
        "sentry_environments": {v: env_for(v) for v in variants},
        "release": f"cache-breaker@{__version__}",
        "handbook_chars": len(HANDBOOK), "handbook_tokens_o200k": count_tokens(HANDBOOK),
        "pricing_source": GEMINI_PRICING_SOURCE_URL if provider == "gemini" else PRICING_SOURCE_URL,
        "pricing_fetched_on": FETCHED_ON, "cost_basis": "equivalent paid-tier cost computed locally",
        "versions": {p: version(p) for p in ("sentry-sdk", "openai-agents", "openai", "google-genai")},
        "pace_s": args.pace_s if provider == "gemini" else None,
        "stopped_early": stopped_early,
        "requests_sent": gemini_runner.stats.requests if gemini_runner else None,
        "retries": ({"retries_429": gemini_runner.stats.retries_429, "wait_s_429": round(gemini_runner.stats.wait_s_429, 1),
                     "retries_transient": gemini_runner.stats.transient_retries,
                     "wait_s_transient": round(gemini_runner.stats.wait_s_transient, 1),
                     "pacing_wait_s": round(gemini_runner.stats.pacing_wait_s, 1),
                     "events": gemini_runner.stats.events} if gemini_runner else None),
        "python": sys.version.split()[0], "platform": platform.platform(),
    }
    (out_dir / "run_meta.json").write_text(json.dumps(meta, indent=2))
    (out_dir / "results.json").write_text(json.dumps(
        {"meta": meta, "sessions": sessions, "turns": turns, "calls": calls, "tool_calls": tool_calls}, indent=2))
    print(f"\n{'[MOCK DATA] ' if mock else ''}wrote {out_dir}")
    return out_dir


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sessions", type=int, default=int(os.environ.get("CB_SESSIONS", 10)))
    p.add_argument("--variant", choices=["baseline", "fixed", "both"], default=os.environ.get("CB_VARIANT", "both"))
    p.add_argument("--provider", choices=["gemini", "openai"], default=os.environ.get("CB_PROVIDER", "gemini"))
    p.add_argument("--model", default=os.environ.get("CB_MODEL"),
                   help="default: gemini-3.5-flash-lite (gemini) or gpt-4.1-mini (openai)")
    p.add_argument("--thinking-level", default=os.environ.get("CB_THINKING_LEVEL", "low"),
                   help="Gemini thinking_level (same for both variants); 'default' leaves the model default")
    p.add_argument("--temperature", type=float, default=float(os.environ.get("CB_TEMPERATURE", 0.2)))
    p.add_argument("--mock", action="store_true", default=os.environ.get("CB_MOCK") == "1")
    p.add_argument("--sentry", choices=["real", "local", "off"], default=None,
                   help="default: real for API runs, local (JSONL capture) for --mock")
    p.add_argument("--label", default="")
    p.add_argument("--max-retries", type=int, default=int(os.environ.get("CB_MAX_RETRIES", 5)),
                   help="retries per model call (429 and transient), each wait capped at 60 s")
    p.add_argument("--pace-s", type=float, default=float(os.environ.get("CB_PACE_S", 5.0)),
                   help="min seconds between Gemini request starts (5.0 = max 12 RPM; free tier allows 15)")
    asyncio.run(main_async(p.parse_args()))


if __name__ == "__main__":
    main()
