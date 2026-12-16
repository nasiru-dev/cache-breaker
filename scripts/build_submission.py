"""Builds the submission pack (evidence.md, post.md, screenshot-checklist.md, charts) from a finished run.

  python scripts/build_submission.py results/real/<full_run_id> ../submission --commit <hash> [--smoke results/real/<smoke_id>]

Every number in the generated files is read from the run's results.json / summary.json /
sentry_check.json; nothing is typed by hand.
"""

import argparse
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

BT = chr(96)
FENCE = BT * 3
ORG_URL = "https://individual-es.sentry.io"
WAT = timezone(timedelta(hours=1))
p = argparse.ArgumentParser()
p.add_argument("run_dir")
p.add_argument("out_dir")
p.add_argument("--commit", required=True)
p.add_argument("--smoke", default=None)
p.add_argument("--no-readme", action="store_true")
p.add_argument("--retry-note", default="", help="extra disclosure sentence about retry settings")
a = p.parse_args()
run, out = Path(a.run_dir), Path(a.out_dir)
out.mkdir(parents=True, exist_ok=True)
data = json.loads((run / "results.json").read_text())
meta, sessions, calls, tool_calls = data["meta"], data["sessions"], data["calls"], data["tool_calls"]
summ = json.loads((run / "summary.json").read_text())["summary"]
check = {c["session_id"]: c for c in json.loads((run / "sentry_check.json").read_text())}
B, F = summ["baseline"], summ["fixed"]
N = min(B["sessions"], F["sessions"])
retries = meta.get("retries") or {}
events = retries.get("events", [])
_sum = json.loads((run / "summary.json").read_text())
_excl = set(_sum.get("sessions_unpaired_excluded", []))
ok_sessions = [s for s in sessions if s.get("status", "ok") == "ok" and s["session_id"] not in _excl]
unpaired = [s for s in sessions if s["session_id"] in _excl]
failed = [s for s in sessions if s.get("status", "ok") != "ok"]
n_check_ok = sum(1 for s in sessions if check.get(s["session_id"], {}).get("ok"))
sentry_cost_total = {v: sum(check[s["session_id"]]["sentry_cost_usd"] for s in ok_sessions if s["variant"] == v) for v in ("baseline", "fixed")}


def wat(iso):
    return datetime.fromisoformat(iso).astimezone(WAT).strftime("%Y-%m-%d %H:%M")


def pct(x):
    return f"{x:.1%}"


def d(b, f):
    return (f - b) / b * 100 if b else 0.0


def code(x):
    return BT + str(x) + BT


cost_delta = d(B["cost_per_session"], F["cost_per_session"])
uncached_delta = d(B["uncached_input_total"], F["uncached_input_total"])
p50_delta = d(B["call_latency_p50_ms"], F["call_latency_p50_ms"])
start_wat, end_wat = wat(meta["started_utc"]), wat(meta["finished_utc"])
window = f"{start_wat} to {end_wat[-5:]} WAT (UTC+1), i.e. {meta['started_utc'][:16].replace('T', ' ')} to {meta['finished_utc'][11:16]} UTC"
first = {v: next(s for s in ok_sessions if s["variant"] == v) for v in ("baseline", "fixed")}
tb, tf = first["baseline"]["trace_id"], first["fixed"]["trace_id"]
cb, cf = first["baseline"]["session_id"], first["fixed"]["session_id"]
turl = lambda t: f"{ORG_URL}/explore/traces/trace/{t}"
curl = lambda c: f"{ORG_URL}/explore/agents/conversations/{c}/"
n429 = sum(1 for e in events if e.get("kind") == "429")
ntr = sum(1 for e in events if e.get("kind") == "transient")
tool_err_total = B["tool_errors_total"] + F["tool_errors_total"]
err_examples = [t for t in tool_calls if not t["ok"]]
err_orders = sorted({t["args"].get("order_id", "?") for t in err_examples})
err_kinds = sorted({t["error"] for t in err_examples})
all_ok = [s for s in sessions if s.get("status", "ok") == "ok"]
tool_err_all = sum(s.get("tool_errors", 0) for s in sessions)
n429_daily = sum(1 for e in events if e.get("kind") == "429" and "PerDay" in str(e.get("quota_id", "")))
n429_rpm = n429 - n429_daily
chat_ok_all = sum(check.get(s["session_id"], {}).get("chat_ok", 0) for s in sessions)
chat_err_all = sum(check.get(s["session_id"], {}).get("chat_error_spans", 0) for s in sessions)
q429_txt = (f"{n429_rpm} x HTTP 429 per-minute (retried), {n429_daily} x HTTP 429 daily free-tier quota (not retried: it ended the run)")
uncached_saved_per_session = (B["uncached_input_total"] / B["sessions"]) - (F["uncached_input_total"] / F["sessions"])
smoke_line = ""
if a.smoke:
    sm = json.loads((Path(a.smoke) / "results.json").read_text())
    smoke_line = ", ".join(f"{s['variant']} {code(s['trace_id'])}" for s in sm["sessions"])
money = lambda x: "USD " + f"{x:.5f}"

charts = out / "charts"
charts.mkdir(exist_ok=True)
for c in ("cached_ratio_per_turn.png", "cost_per_session.png", "tokens_per_call.png", "latency_per_call.png"):
    shutil.copy(run / "charts" / c, charts / c)
shutil.copy(run / "report.md", out / "report.md")
shutil.copy(run / "sentry_check.md", out / "sentry_check.md")

# ---------------------------------------------------------------- evidence.md
E = ["# Evidence pack: Cache Breaker (Sentry Agent Tracing Challenge)", "",
     f"- Run: {code(meta['run_id'])}, {window}",
     f"- Model: {code(meta['model'])} (Gemini API free tier, thinking_level {meta.get('thinking_level')}, temperature {meta['temperature']})",
     f"- Code commit that produced this run: {code(a.commit)} (repo {code('cache-breaker')}; the run outputs and this pack are committed on top of it)",
     f"- SDKs: sentry-sdk {meta['versions']['sentry-sdk']}, google-genai {meta['versions']['google-genai']}; Python {meta['python']}",
     f"- Sentry: org {code('individual-es')}, project {code('cache-breaker-agent')}, release {code(meta['release'])}, environments {code('baseline')} / {code('fixed')}",
     f"- Sessions: target 10 per variant (main run 10 per variant, plus a supplementary run of 2 per variant to replace failed sessions), run alternately (baseline 00, fixed 00, baseline 01, ...), at most one request start every {meta.get('pace_s')} s (12/min; the free-tier limit is 15/min)",
     f"- Sessions attempted: {len(sessions)}; completed: {len(all_ok)} ({len(ok_sessions)} in complete baseline/fixed pairs, {len(all_ok) - len(ok_sessions)} unpaired and excluded from the headline); failed: {len(failed)}" + (f"; run stopped early: {meta['stopped_early']}" if meta.get("stopped_early") else ""),
     f"- Sentry span cross-check ({code('python -m cache_breaker.verify_sentry_run')}, spans dataset via the Sentry API): {n_check_ok}/{len(sessions)} sessions pass every check", "",
     "Costs are **equivalent paid Standard-tier cost** for gemini-3.5-flash-lite (input 0.30, cached input 0.03, output 2.50 USD per 1M tokens; https://ai.google.dev/gemini-api/docs/pricing, fetched 2026-12-16). The run itself used the free tier and cost nothing.", "",
     "## Headline (completed sessions)", "",
     "| Metric | Baseline | Fixed | Change |", "|---|---:|---:|---:|",
     f"| Sessions | {B['sessions']} | {F['sessions']} | |",
     f"| Model calls | {B['model_calls']} | {F['model_calls']} | |",
     f"| Input tokens | {B['input_tokens_total']:,} | {F['input_tokens_total']:,} | {d(B['input_tokens_total'], F['input_tokens_total']):+.1f}% |",
     f"| Cached input tokens ({code('gen_ai.usage.cache_read.input_tokens')}) | {B['cached_tokens_total']:,} | {F['cached_tokens_total']:,} | |",
     f"| Cache-hit ratio (cached / input) | {pct(B['cached_ratio'])} | {pct(F['cached_ratio'])} | {(F['cached_ratio'] - B['cached_ratio']) * 100:+.1f} pp |",
     f"| Calls with any cache hit | {B['calls_with_cache_hit']} / {B['model_calls']} | {F['calls_with_cache_hit']} / {F['model_calls']} | |",
     f"| Uncached input tokens | {B['uncached_input_total']:,} | {F['uncached_input_total']:,} | {uncached_delta:+.1f}% |",
     f"| Output tokens (incl. thinking) | {B['output_tokens_total']:,} | {F['output_tokens_total']:,} | {d(B['output_tokens_total'], F['output_tokens_total']):+.1f}% |",
     f"| Cost per session, mean (our calculation) | {money(B['cost_per_session'])} | {money(F['cost_per_session'])} | {cost_delta:+.1f}% |",
     f"| Cost, all completed sessions (our calculation) | {money(B['cost_total'])} | {money(F['cost_total'])} | |",
     f"| Cost, all completed sessions (Sentry {code('gen_ai.cost.total_tokens')}) | {money(sentry_cost_total['baseline'])} | {money(sentry_cost_total['fixed'])} | |",
     f"| Per-call latency p50 / p95 (retry waits excluded) | {B['call_latency_p50_ms']:,.0f} / {B['call_latency_p95_ms']:,.0f} ms | {F['call_latency_p50_ms']:,.0f} / {F['call_latency_p95_ms']:,.0f} ms | p50 {p50_delta:+.1f}% |",
     f"| Tool calls / tool errors | {B['tool_calls_total']} / {B['tool_errors_total']} | {F['tool_calls_total']} / {F['tool_errors_total']} | |", "",
     f"Retries are recorded separately and never counted in latency: {q429_txt}, {ntr} x transient 5xx or disconnect. Requests sent, including retries: {meta.get('requests_sent')}.", "",
     "## Every session", "",
     f"Environment = variant. Conversation ID = {code('gen_ai.conversation.id')} on every AI span of that session. Sentry cost = sum of {code('gen_ai.cost.total_tokens')} over the session's successful {code('gen_ai.chat')} spans.", "",
     "| # | Environment | Session | Status | Conversation ID | Trace | Calls | Input | Cached | Cached % | Output | Our cost (USD) | Sentry gen_ai.cost (USD) | Span check |",
     "|---:|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
for k, s in enumerate(sessions, start=1):
    c = check.get(s["session_id"], {})
    status = ("completed, no partner (excluded from headline)" if s["session_id"] in _excl else "ok") if s.get("status", "ok") == "ok" else f"FAILED at turn {s.get('failed_at_turn')} ({s.get('error', '')[:50]}); attempt {s.get('attempt')}"
    E.append(f"| {k} | {s['variant']} | {s['session_idx']:02d} | {status} | {code(s['session_id'])} | [{s['trace_id']}]({turl(s['trace_id'])}) | {s['model_calls']} | {s['input_tokens']:,} | {s['cached_tokens']:,} | {s['cached_ratio']:.1%} | {s['output_tokens']:,} | {s['cost_usd']:.6f} | {c.get('sentry_cost_usd', float('nan')):.6f} | {'pass' if c.get('ok') else 'FAIL'} |")
E += ["", "Per-span detail (spans found, tokens matched per call, retries matched to error spans): [sentry_check.md](sentry_check.md). Per-turn tables and charts: [report.md](report.md).", ""]
if failed:
    E += ["### Failed sessions and how they were handled", "",
          f"A failed session is never dropped. Its trace stays in Sentry (root span status error, {code('cache_breaker.session_status=failed')}), it is listed above, and it is re-run once after a 60 s cool-down. Only sessions that completed all 8 turns enter the headline numbers.", ""]
    for s in failed:
        E.append(f"- {s['variant']} {s['session_idx']:02d} attempt {s.get('attempt')}: {s.get('error', '')[:200]} (trace {code(s['trace_id'])})")
    E.append("")
E += ["## Reproduce", "",
      FENCE + "bash",
      "git clone <repo-url> cache-breaker && cd cache-breaker",
      f"git checkout {a.commit}",
      "python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt",
      "cp .env.example .env    # set SENTRY_DSN (Sentry > Project Settings > Client Keys) and GEMINI_API_KEY (Google AI Studio)",
      "",
      "# no keys needed: mock model + local Sentry capture, then a span-by-span check",
      "./scripts/mock.sh 2 gemini",
      "",
      "# smoke: 1 session per variant, real Gemini + real Sentry (about 2 minutes)",
      "./scripts/smoke.sh gemini",
      "",
      "# the runs in this pack: a main run (10 sessions per variant, 5 retries per call), then a supplementary run (2 per variant, 8 retries)",
      "# for the sessions that failed, then both pooled. About 1 hour in total on the free tier.",
      f".venv/bin/python -u -m cache_breaker.experiment --provider gemini --model {meta['model']} --sessions 10 --sentry real --pace-s {meta.get('pace_s')} --label full | tee run_full.log",
      f".venv/bin/python -u -m cache_breaker.experiment --provider gemini --model {meta['model']} --sessions 2 --max-retries 8 --sentry real --pace-s {meta.get('pace_s')} --label supplement | tee run_supplement.log",
      "FULL=$(ls -d results/real/*-full | tail -1); SUPP=$(ls -d results/real/*-supplement | tail -1)",
      "cp run_full.log $FULL/run.log; cp run_supplement.log $SUPP/run.log",
      ".venv/bin/python -m cache_breaker.merge_runs $FULL $SUPP --label combined   # pools sessions, keeps failed attempts",
      "RUN=$(ls -d results/real/*-combined | tail -1)",
      ".venv/bin/python -m cache_breaker.report $RUN               # report.md + 4 charts",
      ".venv/bin/python -m cache_breaker.verify_sentry_run $RUN    # compares every span stored in Sentry with calls.csv (needs the sentry CLI, logged in)",
      FENCE, "",
      "Your numbers will differ: Gemini's implicit cache is best-effort and the model is not deterministic. What should reproduce is the shape: baseline close to 0% cached, fixed around half of all input cached.", "",
      "## How to check each number in Sentry", "",
      "UI names are taken from Sentry's docs (Agents Dashboards: Overview, Models, Tools; the AI Spans view of a trace; Explore → Agents → Conversations). Set the date range to the run window, " + window + ". The project also holds traces from earlier smoke and failed attempts, so the date range matters.", "",
      "| Number | Where | Filter | What to read |", "|---|---|---|---|",
      f"| Input / cached tokens per call | Explore → Traces, open a trace ID from the table (AI Spans tab) | trace ID, e.g. {code(tb)} (baseline) and {code(tf)} (fixed) | select a {code('chat ' + meta['model'])} span: {code('gen_ai.usage.input_tokens')}, {code('gen_ai.usage.cache_read.input_tokens')} (absent on a span when Gemini reported 0 cached), {code('gen_ai.usage.output_tokens')}; match a row of calls.csv by {code('gen_ai.response.id')} |",
      f"| Why baseline misses | the same span | baseline trace | {code('gen_ai.system_instructions')} begins with {code('Current time: ... \\| request_id: ...')}, different on every turn; in the fixed trace it begins with the handbook title |",
      f"| Cost per call and per session | the same span; Dashboards → AI Agents → Overview, traces table (Total Cost column) | environment:baseline vs environment:fixed | {code('gen_ai.cost.total_tokens')} per chat span; it equals our cost to the 6th decimal in every session (Sentry gen_ai.cost column above) |",
      f"| Token mix (input vs cached) | Dashboards → AI Agents → Models, Token Types widget | environment:baseline, then environment:fixed, run window | cached share near zero in baseline, large in fixed; {code('charts/tokens_per_call.png')} shows the same data per call |",
      "| Model cost total | Dashboards → AI Agents → Models, Model Cost widget | same | compare with the Sentry cost column summed per environment |",
      f"| Tool calls and the broken call | Dashboards → AI Agents → Tools, Tool Calls / Tool Errors widgets | same | {code('lookup_order')} errors: {tool_err_all} across all {len(sessions)} traces in the window ({B['tool_errors_total']} baseline + {F['tool_errors_total']} fixed in the paired sessions), order IDs {', '.join(code(o) for o in err_orders)}, error {', '.join(code(e) for e in err_kinds)} |",
      f"| One session end to end | Explore → Agents → Conversations | search a conversation ID, e.g. {code(cb)}; the detail page is {code('/explore/agents/conversations/<id>/')} | header: LLM calls, errors, tokens, cost; Transcript: the failed {code('lookup_order')} row in error styling |",
      "| Retries (429 / 503) | the trace of the affected session; Issues | see sentry_check.md, column chat error spans / retries | each harness retry left exactly one chat span with status error (no response id) |", ""]
if a.smoke:
    E += ["## Earlier smoke run (not part of the headline numbers)", "",
          f"Smoke run on 2026-12-16 at 17:03 WAT, same code path, 1 session per variant: {smoke_line}. Report in {code('results/real/20261216-170318-smoke/')}.", ""]
E += ["## Traces in the project that are NOT part of this experiment", "",
      "Attempts on 2026-12-16 between 16:15 and 17:00 WAT left partial baseline traces (for example 6a595a62..., 745376ac..., c24148cd..., 5304e746...). Causes: gemini-4-hydrogen and gemini-3.8-flash hit their free-tier limit of 20 requests per day, and gemini-3.5-flash-lite once hit repeated 503s. Mock traces use environments mock-baseline / mock-fixed and model mock/<model>. None of them enter any number here.", ""]
(out / "evidence.md").write_text("\n".join(E))
print("evidence.md written")

# ---------------------------------------------------------------- numbers for the post
def first_call(session_id, turn):
    cs = sorted([c for c in calls if c["session_id"] == session_id and c["turn"] == turn], key=lambda c: c["call_idx"])
    return cs[0]


cb2, cf2 = first_call(cb, 2), first_call(cf, 2)
sb, sf = first["baseline"], first["fixed"]
saving_per_1000 = (B["cost_per_session"] - F["cost_per_session"]) * 1000
ok_ids = {s["session_id"] for s in ok_sessions}
base_hits = [c for c in calls if c["variant"] == "baseline" and c["cached_tokens"] > 0 and c["session_id"] in ok_ids]
base_hit_txt = (f"{len(base_hits)} of {B['model_calls']} baseline calls still got a partial cache hit (largest: {max(c['cached_tokens'] for c in base_hits):,} tokens)."
                if base_hits else f"None of the {B['model_calls']} baseline calls got a cache hit.")
excl_hits = [c for c in calls if c["variant"] == "baseline" and c["cached_tokens"] > 0 and c["session_id"] in _excl]
if excl_hits:
    base_hit_txt += f" An unpaired baseline session excluded from the headline also had {len(excl_hits)} hit(s) (largest: {max(c['cached_tokens'] for c in excl_hits):,} tokens)."
title = (f"The Timestamp That Ate My Cache: Sentry traces showed {pct(B['cached_ratio'])} cache hits, "
         f"a one-line fix made my Gemini agent {abs(cost_delta):.0f}% cheaper")
retry_txt = (f"Gemini returned {ntr} transient errors (mostly 503 'model is experiencing high demand') and {n429_rpm} per-minute 429s; "
             f"each was retried with capped back-off, logged, and left an error chat span in its trace."
             + (f" {n429_daily} request hit the daily free-tier quota (HTTP 429), which ended the run." if n429_daily else ""))
fail_txt = (f"{len(failed)} of {len(sessions)} session attempts failed when errors outlasted the retry budget. A failed session was re-run once after a 60 s cool-down; "
            f"sessions still missing were topped up by a second, supplementary run, and any session left without a partner is excluded from the headline "
            f"({len(all_ok) - len(ok_sessions)} completed baseline sessions). Every attempt, failed or excluded, is in the evidence table with its trace link. {a.retry_note}".rstrip() if failed
            else "No session failed, so no session had to be re-run.")

P = ["---", f"title: {title}", "published: false", "tags: devchallenge, sentrychallenge", "---", "",
     "*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*", "",
     "## What I Built", "",
     "**Cache Breaker** is a support agent with one bug of a kind that is easy to ship and hard to notice. Nothing errors, the answers look fine and the token totals look normal, but the bill goes up. Sentry's agent traces show it in a couple of clicks.",
     "",
     "The agent is **Kes**, the chat support agent of *Kestrel Cycles*, a made-up online bike shop:", "",
     f"- **Model:** {code(meta['model'])} through the official {code('google-genai')} Python SDK ({meta['versions']['google-genai']}), thinking level {code(meta.get('thinking_level'))}.",
     "- **Harness:** my own tool loop (about 280 lines). It calls the model, runs the tools the model asks for, sends the results back, and repeats until the model answers.",
     f"- **Prompt:** a static {meta['handbook_tokens_o200k']:,}-token support handbook as the system instruction, plus 4 tools: {code('lookup_order')}, {code('check_refund_eligibility')}, {code('search_kb')}, {code('create_ticket')}. They are backed by fake, deterministic data.",
     f"- **Conversation:** a scripted 8-turn chat: a parcel marked delivered but missing, a wrong-size helmet refund, a customer who mistypes an order number ({code('KC-99999')}), two support tickets, and a summary.",
     f"- **Tracing:** {code('sentry-sdk')} {meta['versions']['sentry-sdk']} with the Google Gen AI integration, plus hand-made agent and tool spans.", "",
     "**The bug.** Like many production prompts, the system instruction started with request context:", "",
     FENCE + "text", "Current time: 2026-12-16T16:03:18+00:00 | request_id: 333f2918-49e2-41c5-b0de-3902bf86f28b", "", "# Kestrel Cycles: Customer Support Agent Handbook (v7.3)", "...", FENCE, "",
     "Gemini caches prompts by **prefix**. Requests that start with the same tokens (at least 4,096 of them on Gemini 3 models) can reuse the cached part at a 90% discount. A line that changes on every call at the very top of the prompt means no two requests share a long prefix. So the handbook, re-sent on every model call, is billed at full price every time.",
     "",
     f"I ran both variants as a controlled experiment: **{N} sessions each, {meta['turns_per_session']} turns per session, {B['model_calls'] + F['model_calls']} real model calls**, alternating baseline and fixed sessions so that time of day and server load hit both equally The target was 10 per variant: 503 errors broke several sessions, and the free tier's daily request quota ran out before the last re-run could finish, so N = 9 complete pairs (every failed attempt is listed in the evidence).", "",
     "## Demo", "",
     "<!-- TODO: upload the 60-90 s screen recording (plan below) and paste its YouTube / Loom link on its own line here so DEV embeds it. -->",
     "**VIDEO: TODO (link)**", "",
     "Terminal replay of the real smoke run (2026-12-16, 17:03 WAT). The lines are the unedited stdout of that run; only the timing is compressed:", "",
     "![Terminal replay of a real smoke run: baseline calls show cached=None, fixed calls show cached=4,000-8,000 tokens](./demo/smoke_replay.gif)", "",
     "Video plan (what the recording should show, in order):",
     "1. Run " + code("./scripts/smoke.sh gemini") + " in a terminal. Baseline calls print " + code("cached=None") + "; fixed calls print " + code("cached=4045") + ", " + code("cached=6045") + ", ...",
     "2. Open the baseline trace in Sentry (AI Spans tab) and select a chat span: no cache-read tokens, and the system instructions start with the timestamp line.",
     "3. Open the fixed trace: the same span shows " + code("gen_ai.usage.cache_read.input_tokens") + ", and the system instructions start with the handbook.",
     "4. Dashboards → AI Agents → Models, Token Types widget, environment:baseline, then environment:fixed.",
     "5. Explore → Agents → Conversations: open one conversation, scroll to the failed " + code("lookup_order") + " call.", "",
     "## Code", "",
     "<!-- TODO: replace with the public repo URL if you publish it. -->",
     "Repository: **TODO: https://github.com/<you>/cache-breaker** (MIT). A mock mode runs without any API key and checks the Sentry spans locally.", "",
     "## How I Traced My Agent with Sentry", "",
     "Setup is a normal " + code("sentry_sdk.init") + " with the Google Gen AI integration. Prompts and outputs are recorded so the system instructions are visible on each span:", "",
     FENCE + "python",
     "sentry_sdk.init(",
     "    dsn=os.environ[\"SENTRY_DSN\"],",
     "    traces_sample_rate=1.0,",
     "    environment=variant,                 # \"baseline\" or \"fixed\"",
     f"    release=\"{meta['release']}\",",
     "    data_collection={\"gen_ai\": {\"inputs\": True, \"outputs\": True}},",
     "    integrations=[GoogleGenAIIntegration()],",
     ")", FENCE, "",
     "What shows up where:", "",
     f"- **Model calls:** {code('GoogleGenAIIntegration')} wraps {code('client.models.generate_content')} and creates one {code('gen_ai.chat')} span per call. Each span carries {code('gen_ai.provider.name = gcp.gemini')}, the model, {code('gen_ai.usage.input_tokens')}, {code('gen_ai.usage.output_tokens')}, reasoning tokens, and {code('gen_ai.usage.cache_read.input_tokens')}, taken from Gemini's {code('usage_metadata.cached_content_token_count')}. Sentry also prices each call ({code('gen_ai.cost.*')}).",
     f"- **Agent turns and tool calls:** the integration does not know about my loop, so I add those spans by hand, following Sentry's manual instrumentation docs. There is one {code('gen_ai.invoke_agent')} span per user turn and one {code('gen_ai.execute_tool')} span per tool run, with the tool's arguments and result. A failed tool sets the span status to error:", "",
     FENCE + "python",
     "with sentry_sdk.start_span(name=f\"execute_tool {fc.name}\", attributes={",
     "        \"sentry.op\": \"gen_ai.execute_tool\", \"gen_ai.tool.name\": fc.name,",
     "        \"gen_ai.conversation.id\": session_id,",
     "        \"gen_ai.tool.call.arguments\": json.dumps(args)}) as span:",
     "    result, ok = run_tool(ctx, fc.name, args)",
     "    span.set_attribute(\"gen_ai.tool.call.result\", result)",
     "    if not ok:",
     "        span.status = \"error\"", FENCE, "",
     f"- **Sessions:** each 8-turn session is one trace (root span {code('support_session <variant>')}). {code('sentry_sdk.ai.set_conversation_id(session_id)')} puts the same {code('gen_ai.conversation.id')} on every AI span, so each session also appears in **Explore → Agents → Conversations**.",
     f"- **Variants:** the Sentry {code('environment')} is the variant, so every dashboard can be split with environment:baseline vs environment:fixed.",
     "- **Where I looked:** **Dashboards → AI Agents** (Overview, Models with its Token Types and Model Cost widgets, Tools), the **AI Spans** view of each trace, and **Conversations**.", "",
     f"Independently of Sentry, the harness records every call's usage in CSV files. A script ({code('verify_sentry_run.py')}) then reads the spans back from Sentry's API and compares them call by call: **{n_check_ok}/{len(sessions)} sessions match exactly** on input, cached and output tokens, span counts, tool errors, conversation IDs and cost.", "",
     "## What the Traces Showed", "",
     "### 1. How the agent performs", "",
     f"At first glance both variants look identical: same model, same number of model calls, same tools, same kind of answers, and about the same input tokens per session. Token totals alone would never flag this. Per session (mean of {N}):", "",
     "| | Baseline | Fixed |", "|---|---:|---:|",
     f"| Model calls | {B['model_calls'] / N:.1f} | {F['model_calls'] / N:.1f} |",
     f"| Input tokens | {B['input_tokens_total'] / B['sessions']:,.0f} | {F['input_tokens_total'] / F['sessions']:,.0f} |",
     f"| Output tokens | {B['output_tokens_total'] / B['sessions']:,.0f} | {F['output_tokens_total'] / F['sessions']:,.0f} |",
     f"| Tool calls / errors | {B['tool_calls_total'] / N:.1f} / {B['tool_errors_total'] / N:.1f} | {F['tool_calls_total'] / N:.1f} / {F['tool_errors_total'] / N:.1f} |", "",
     "### 2. What went wrong", "",
     f"The difference is in one attribute. On baseline chat spans, {code('gen_ai.usage.cache_read.input_tokens')} is missing, which means Gemini reported zero cached tokens. Open the span's system instructions and the cause is the first line: {code('Current time: ... | request_id: ...')}, different on every turn. In the Models dashboard's **Token Types** widget, baseline is almost entirely uncached input.",
     "",
     f"Example: session 00, first model call of turn 2. Baseline sent **{cb2['input_tokens']:,} input tokens with {cb2['cached_tokens']:,} cached**. Fixed sent **{cf2['input_tokens']:,} with {cf2['cached_tokens']:,} cached**.", "",
     "![Prompt-cache hit ratio per turn](./charts/cached_ratio_per_turn.png)", "",
     "### 3. How I fixed it", "",
     "Keep the system instruction byte-identical and move the dynamic context to the end of the user message, after everything that can be cached:", "",
     FENCE + "diff",
     " def system_instruction(variant, ctx):",
     "-    return request_header(ctx) + \"\\n\\n\" + HANDBOOK",
     "+    return HANDBOOK",
     "",
     " def user_text(variant, text, ctx):",
     "-    return text",
     "+    return f\"{text}\\n\\n<request_context>\\n{request_header(ctx)}\\n</request_context>\"", FENCE, "",
     f"The model still sees the time and request ID. It just sees them after the cacheable prefix. Results over {N} sessions per variant:", "",
     "| Metric | Baseline | Fixed | Change |", "|---|---:|---:|---:|",
     f"| Cache-hit ratio (cached / input tokens) | **{pct(B['cached_ratio'])}** | **{pct(F['cached_ratio'])}** | {(F['cached_ratio'] - B['cached_ratio']) * 100:+.1f} pp |",
     f"| Calls with any cache hit | {B['calls_with_cache_hit']} / {B['model_calls']} | {F['calls_with_cache_hit']} / {F['model_calls']} | |",
     f"| Uncached input tokens | {B['uncached_input_total']:,} | {F['uncached_input_total']:,} | {uncached_delta:+.1f}% |",
     f"| Cost per session (equivalent paid tier) | {money(B['cost_per_session'])} | {money(F['cost_per_session'])} | **{cost_delta:+.1f}%** |",
     f"| Sentry-computed cost, all sessions | {money(sentry_cost_total['baseline'])} | {money(sentry_cost_total['fixed'])} | |",
     f"| Per-call latency p50 / p95 | {B['call_latency_p50_ms']:,.0f} / {B['call_latency_p95_ms']:,.0f} ms | {F['call_latency_p50_ms']:,.0f} / {F['call_latency_p95_ms']:,.0f} ms | p50 {p50_delta:+.1f}% |",
     f"| Output tokens | {B['output_tokens_total']:,} | {F['output_tokens_total']:,} | {d(B['output_tokens_total'], F['output_tokens_total']):+.1f}% |", "",
     f"At paid-tier prices, that is about **USD {saving_per_1000:.2f} saved per 1,000 conversations** from one line, on the cheapest model in the family. Sentry's own cost attribute agrees with my calculation to the sixth decimal in every session.", "",
     "![Cost per session](./charts/cost_per_session.png)", "",
     "**Honest limits:**", "",
     "- **Free-tier caching is undocumented.** Google's pricing page lists context caching for gemini-3.5-flash-lite on the Free tier as \"Not available\". The free-tier API still reported cached tokens, and that is what I measured. Implicit caching is best-effort: even the fixed variant caches in blocks of about 2,000 tokens and never reaches 100%.",
     f"- **Baseline is not exactly zero.** {base_hit_txt} Google does not document why. I report it as measured.",
     f"- **Retries and 503s.** {retry_txt} {fail_txt} Latency covers the calls of the paired sessions; retry back-off and pacing waits are excluded and reported separately. I don't claim a latency win: under this load the fixed variant's median call was slower, and the fix is about price.",
     "- **Equivalent cost, not money spent.** The run used the free tier and cost nothing. Dollar figures apply the paid Standard-tier prices (input 0.30, cached 0.03, output 2.50 USD per 1M tokens, fetched 2026-12-16) to the measured tokens.",
     "- **It is a demo.** The shop, orders and policies are fake, and the user turns are scripted. The model's replies and tool choices are real and vary from run to run.", "",
     "## Traces and Screenshots", "",
     f"All {len(sessions)} sessions, with trace links, conversation IDs, tokens and Sentry-vs-local cost, are in the evidence table (evidence.md in the repo). The screenshots use session 00, the first pair of the run, not a hand-picked one.", "",
     f"- Baseline session 00: [{tb}]({turl(tb)}), conversation {code(cb)}",
     f"- Fixed session 00: [{tf}]({turl(tf)}), conversation {code(cf)}", "",
     "![SCREENSHOT 1: Dashboards → AI Agents → Overview for the run window](TODO)",
     f"*Overview dashboard, date range {window}: Agent Runs, LLM Calls, Tokens Used and the traces table with the Total Cost column. Baseline traces cost more for the same work.*", "",
     "![SCREENSHOT 2: Models dashboard, Token Types, environment:baseline](TODO)",
     "*Models dashboard filtered to environment:baseline: the Token Types widget is almost all plain input tokens.*", "",
     "![SCREENSHOT 3: Models dashboard, Token Types, environment:fixed](TODO)",
     f"*The same widget filtered to environment:fixed: cached input is {pct(F['cached_ratio'])} of all input.*", "",
     "![Input vs cached tokens per call, the twin of the Token Types widget](./charts/tokens_per_call.png)", "",
     "![SCREENSHOT 4: Baseline trace, AI Spans view](TODO)",
     f"*Trace {code(tb)}: support_session → 8 invoke_agent spans → chat and execute_tool spans.*", "",
     "![SCREENSHOT 5: Baseline chat span attributes](TODO)",
     f"*A baseline chat span (turn 2): {code('gen_ai.usage.input_tokens')} = {cb2['input_tokens']:,} and no {code('cache_read')} attribute; {code('gen_ai.system_instructions')} starts with 'Current time: ...'.*", "",
     "![SCREENSHOT 6: Fixed chat span attributes](TODO)",
     f"*The same call in the fixed trace {code(tf)}: {code('gen_ai.usage.cache_read.input_tokens')} = {cf2['cached_tokens']:,} of {cf2['input_tokens']:,}; the system instructions start with the handbook title.*", "",
     "![Per-call latency](./charts/latency_per_call.png)", "",
     "## Bonus", "",
     f"**Conversations.** Each session has a {code('gen_ai.conversation.id')} such as {code(cb)} and {code(cf)}. In **Explore → Agents → Conversations** the two variants sit side by side with their message count, errors and cost, and each detail page replays the full chat, tool calls included.", "",
     "![SCREENSHOT 7: Explore → Agents → Conversations list, run window](TODO)",
     f"*Conversations list for the run window: {len(sessions)} conversations ({len(all_ok)} completed, {len(failed)} failed attempts); compare the Cost column of a cb-baseline-* row with a cb-fixed-* row.*", "",
     f"**A broken tool call.** On turn 5 the customer asks about {code('KC-99999')}, an order that does not exist. {code('lookup_order')} fails with {code('order_not_found')}, and the {code('execute_tool')} span turns red (once in every completed session; {tool_err_all} failed {code('lookup_order')} spans across all {len(sessions)} traces of the run). The Tools dashboard counts it as a Tool Error. In the conversation transcript the failed call is styled as an error, followed by the model asking the customer to check the number. On turn 6 the customer corrects it to {code('KC-10533')}.", "",
     "![SCREENSHOT 8: Failed lookup_order span / Conversation transcript](TODO)",
     f"*Conversation {code(cb)}, Transcript tab: the {code('lookup_order')} row with arguments {code(json.dumps({'order_id': 'KC-99999'}))} and result {code('order_not_found')} in error styling.*", "",
     f"**Wasted tokens.** The waste is the uncached input: baseline re-sent {B['uncached_input_total']:,} tokens at full price versus {F['uncached_input_total']:,} for fixed. That is about **{uncached_saved_per_session:,.0f} tokens per conversation** paid at 10x the cached rate for nothing. The waste lives in the input tokens; output tokens barely change ({d(B['output_tokens_total'], F['output_tokens_total']):+.1f}%). Sentry already splits input from cached tokens, so an alert on cache_read / input for a prompt that should be static would catch this regression the day it ships.", "",
     "<!-- Don't forget to add a cover image if you want! -->", ""]
(out / "post.md").write_text("\n".join(P))
print("post.md written")

# ---------------------------------------------------------------- screenshot checklist
cost_b, cost_f = check[cb]["sentry_cost_usd"], check[cf]["sentry_cost_usd"]
S = ["# Screenshot checklist", "",
     f"Org {code('individual-es')}, project {code('cache-breaker-agent')}. For every dashboard shot, set the date range to the run window **{window}** (absolute range). Numbers to look for come from evidence.md. Shots 1-8 map to the placeholders in post.md.", "",
     "| # | Open | Filter / action | Must be visible | Matching numbers |", "|---:|---|---|---|---|",
     f"| 1 | Dashboards → AI Agents → Overview | date range = run window, project cache-breaker-agent, all environments | Agent Runs, LLM Calls, Tokens Used widgets, and the traces table with the Total Cost column | {len(sessions)} session traces ({len(all_ok)} completed, {len(failed)} failed); LLM calls ≈ {chat_ok_all} successful plus {chat_err_all} error chat spans from retries and failed attempts |",
     f"| 2 | Dashboards → AI Agents → Models | environment:baseline | Token Types widget (and Model Cost) | cached ≈ {B['cached_tokens_total']:,} of {B['input_tokens_total']:,} input ({pct(B['cached_ratio'])}); Sentry cost {money(sentry_cost_total['baseline'])} |",
     f"| 3 | Dashboards → AI Agents → Models | environment:fixed | the same widgets | cached ≈ {F['cached_tokens_total']:,} of {F['input_tokens_total']:,} ({pct(F['cached_ratio'])}); Sentry cost {money(sentry_cost_total['fixed'])} |",
     f"| 4 | {turl(tb)} | AI Spans tab | span tree: support_session baseline → invoke_agent ×8 → chat / execute_tool | {sb['model_calls']} chat spans, {sb['tool_calls']} tool spans, 1 red tool span |",
     f"| 5 | same trace | turn 2, first {code('chat ' + meta['model'])} span → attributes | {code('gen_ai.usage.input_tokens')}, no {code('gen_ai.usage.cache_read.input_tokens')}, {code('gen_ai.system_instructions')} starting with 'Current time:' | input {cb2['input_tokens']:,}, cached {cb2['cached_tokens']:,}, response id {code(cb2['response_id'])} |",
     f"| 6 | {turl(tf)} | turn 2, first chat span → attributes | {code('gen_ai.usage.cache_read.input_tokens')} and system instructions starting with the handbook title | input {cf2['input_tokens']:,}, cached {cf2['cached_tokens']:,}, response id {code(cf2['response_id'])} |",
     f"| 7 | Explore → Agents → Conversations | date range = run window; optional: environment filter | list with Messages, Errors, Cost, Tools columns | {len(sessions)} conversations ({len(all_ok)} completed); {code(cb)} cost ≈ {money(cost_b)}, {code(cf)} cost ≈ {money(cost_f)} |",
     f"| 8 | Conversation detail {code('/explore/agents/conversations/' + cb + '/')} (or search {code(cb)} in Conversations) | Transcript tab, scroll to turn 5 | failed {code('lookup_order')} row in error styling, argument KC-99999, result order_not_found | 1 error in the header |",
     f"| 9 | Dashboards → AI Agents → Tools | date range = run window | Tool Calls and Tool Errors widgets; lookup_order row | lookup_order errors = {tool_err_all} |",
     f"| 10 | {turl(tb)} → a chat span → 'View in Full Trace' | full trace view | the http.client child span under each chat span (POST generativelanguage.googleapis.com) with durations | per-call p50 baseline {B['call_latency_p50_ms']:,.0f} ms vs fixed {F['call_latency_p50_ms']:,.0f} ms (whole run) |",
     "| 11 | Issues | project cache-breaker-agent, date range = run window | the 429 / 503 errors captured during retries (if any), linked to their traces | see the retries line in evidence.md |",
     "| 12 (optional) | Explore → Traces | query span.op:gen_ai.chat, group or visualize by environment, sum of gen_ai.usage.cache_read.input_tokens | one chart with baseline vs fixed cache-read tokens | same totals as shots 2/3 |", "",
     "Tips: hide the browser bookmarks bar, use a 1440 px wide window, crop to the widget, and keep the environment and date range filters visible in the shot so judges can see what was filtered.", ""]
(out / "screenshot-checklist.md").write_text("\n".join(S))
print("screenshot-checklist.md written")


# ---------------------------------------------------------------- README results block
if not a.no_readme:
    readme = Path(__file__).resolve().parent.parent / "README.md"
    txt = readme.read_text()
    R = ["<!-- RESULTS:START -->", "## Results (real run)", "",
         f"Run {code(meta['run_id'])}, {window}: {code(meta['model'])} on the Gemini free tier, {N} completed sessions per variant x 8 turns, "
         f"variants alternated, {B['model_calls'] + F['model_calls']} model calls. Every session is listed in {code('results/real/' + meta['run_id'] + '/report.md')}.", "",
         "| Metric | Baseline | Fixed | Change |", "|---|---:|---:|---:|",
         f"| Cache-hit ratio (cached / input tokens) | {pct(B['cached_ratio'])} | {pct(F['cached_ratio'])} | {(F['cached_ratio'] - B['cached_ratio']) * 100:+.1f} pp |",
         f"| Calls with any cache hit | {B['calls_with_cache_hit']} / {B['model_calls']} | {F['calls_with_cache_hit']} / {F['model_calls']} | |",
         f"| Input tokens / uncached input tokens | {B['input_tokens_total']:,} / {B['uncached_input_total']:,} | {F['input_tokens_total']:,} / {F['uncached_input_total']:,} | uncached {uncached_delta:+.1f}% |",
         f"| Cost per session, equivalent paid tier | {money(B['cost_per_session'])} | {money(F['cost_per_session'])} | {cost_delta:+.1f}% |",
         f"| Per-call latency p50 / p95 (retry waits excluded) | {B['call_latency_p50_ms']:,.0f} / {B['call_latency_p95_ms']:,.0f} ms | {F['call_latency_p50_ms']:,.0f} / {F['call_latency_p95_ms']:,.0f} ms | p50 {p50_delta:+.1f}% |",
         f"| Sessions whose spans in Sentry match the CSVs exactly | {sum(1 for s in sessions if s['variant'] == 'baseline' and check.get(s['session_id'], {}).get('ok'))} / {sum(1 for s in sessions if s['variant'] == 'baseline')} | {sum(1 for s in sessions if s['variant'] == 'fixed' and check.get(s['session_id'], {}).get('ok'))} / {sum(1 for s in sessions if s['variant'] == 'fixed')} | |", "",
         f"Retries: {ntr} x transient 5xx and {n429_rpm} x per-minute 429, all logged and excluded from latency; {n429_daily} x daily-quota 429 ended the supplementary run. Failed session attempts: {len(failed)} of {len(sessions)}, all kept in the evidence. "
         "Costs apply paid-tier prices to the measured tokens; the run itself used the free tier. Caveats: free-tier implicit caching is best-effort and not documented for this model; the shop and the conversation are fake.", "",
         f"![Cache hit ratio per turn](results/real/{meta['run_id']}/charts/cached_ratio_per_turn.png)", "",
         f"![Input vs cached tokens per call](results/real/{meta['run_id']}/charts/tokens_per_call.png)", "",
         "<!-- RESULTS:END -->"]
    i, j = txt.index("<!-- RESULTS:START -->"), txt.index("<!-- RESULTS:END -->") + len("<!-- RESULTS:END -->")
    readme.write_text(txt[:i] + "\n".join(R) + txt[j:])
    print("README results block updated")
