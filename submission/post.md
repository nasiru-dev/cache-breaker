---
title: The Timestamp That Ate My Cache: Sentry traces showed 0.6% cache hits, a one-line fix made my Gemini agent 37% cheaper
published: false
tags: devchallenge, sentrychallenge
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

## What I Built

**Cache Breaker** is a support agent with one bug of a kind that is easy to ship and hard to notice. Nothing errors, the answers look fine and the token totals look normal, but the bill goes up. Sentry's agent traces show it in a couple of clicks.

The agent is **Kes**, the chat support agent of *Kestrel Cycles*, a made-up online bike shop:

- **Model:** `gemini-3.5-flash-lite` through the official `google-genai` Python SDK (3.10.0), thinking level `low`.
- **Harness:** my own tool loop (about 280 lines). It calls the model, runs the tools the model asks for, sends the results back, and repeats until the model answers.
- **Prompt:** a static 4,295-token support handbook as the system instruction, plus 4 tools: `lookup_order`, `check_refund_eligibility`, `search_kb`, `create_ticket`. They are backed by fake, deterministic data.
- **Conversation:** a scripted 8-turn chat: a parcel marked delivered but missing, a wrong-size helmet refund, a customer who mistypes an order number (`KC-99999`), two support tickets, and a summary.
- **Tracing:** `sentry-sdk` 3.1.0 with the Google Gen AI integration, plus hand-made agent and tool spans.

**The bug.** Like many production prompts, the system instruction started with request context:

```text
Current time: 2026-12-16T16:03:18+00:00 | request_id: 333f2918-49e2-41c5-b0de-3902bf86f28b

# Kestrel Cycles: Customer Support Agent Handbook (v7.3)
...
```

Gemini caches prompts by **prefix**. Requests that start with the same tokens (at least 4,096 of them on Gemini 3 models) can reuse the cached part at a 90% discount. A line that changes on every call at the very top of the prompt means no two requests share a long prefix. So the handbook, re-sent on every model call, is billed at full price every time.

I ran both variants as a controlled experiment: **9 sessions each, 8 turns per session, 270 real model calls**, alternating baseline and fixed sessions so that time of day and server load hit both equally The target was 10 per variant: 503 errors broke several sessions, and the free tier's daily request quota ran out before the last re-run could finish, so N = 9 complete pairs (every failed attempt is listed in the evidence).

## Demo

<!-- TODO: upload the 60-90 s screen recording (plan below) and paste its YouTube / Loom link on its own line here so DEV embeds it. -->
**VIDEO: TODO (link)**

Terminal replay of the real smoke run (2026-12-16, 17:03 WAT). The lines are the unedited stdout of that run; only the timing is compressed:

![Terminal replay of a real smoke run: baseline calls show cached=None, fixed calls show cached=4,000-8,000 tokens](./demo/smoke_replay.gif)

Video plan (what the recording should show, in order):
1. Run `./scripts/smoke.sh gemini` in a terminal. Baseline calls print `cached=None`; fixed calls print `cached=4045`, `cached=6045`, ...
2. Open the baseline trace in Sentry (AI Spans tab) and select a chat span: no cache-read tokens, and the system instructions start with the timestamp line.
3. Open the fixed trace: the same span shows `gen_ai.usage.cache_read.input_tokens`, and the system instructions start with the handbook.
4. Dashboards → AI Agents → Models, Token Types widget, environment:baseline, then environment:fixed.
5. Explore → Agents → Conversations: open one conversation, scroll to the failed `lookup_order` call.

## Code

<!-- TODO: replace with the public repo URL if you publish it. -->
Repository: **TODO: https://github.com/<you>/cache-breaker** (MIT). A mock mode runs without any API key and checks the Sentry spans locally.

## How I Traced My Agent with Sentry

Setup is a normal `sentry_sdk.init` with the Google Gen AI integration. Prompts and outputs are recorded so the system instructions are visible on each span:

```python
sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    traces_sample_rate=1.0,
    environment=variant,                 # "baseline" or "fixed"
    release="cache-breaker@0.1.0",
    data_collection={"gen_ai": {"inputs": True, "outputs": True}},
    integrations=[GoogleGenAIIntegration()],
)
```

What shows up where:

- **Model calls:** `GoogleGenAIIntegration` wraps `client.models.generate_content` and creates one `gen_ai.chat` span per call. Each span carries `gen_ai.provider.name = gcp.gemini`, the model, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, reasoning tokens, and `gen_ai.usage.cache_read.input_tokens`, taken from Gemini's `usage_metadata.cached_content_token_count`. Sentry also prices each call (`gen_ai.cost.*`).
- **Agent turns and tool calls:** the integration does not know about my loop, so I add those spans by hand, following Sentry's manual instrumentation docs. There is one `gen_ai.invoke_agent` span per user turn and one `gen_ai.execute_tool` span per tool run, with the tool's arguments and result. A failed tool sets the span status to error:

```python
with sentry_sdk.start_span(name=f"execute_tool {fc.name}", attributes={
        "sentry.op": "gen_ai.execute_tool", "gen_ai.tool.name": fc.name,
        "gen_ai.conversation.id": session_id,
        "gen_ai.tool.call.arguments": json.dumps(args)}) as span:
    result, ok = run_tool(ctx, fc.name, args)
    span.set_attribute("gen_ai.tool.call.result", result)
    if not ok:
        span.status = "error"
```

- **Sessions:** each 8-turn session is one trace (root span `support_session <variant>`). `sentry_sdk.ai.set_conversation_id(session_id)` puts the same `gen_ai.conversation.id` on every AI span, so each session also appears in **Explore → Agents → Conversations**.
- **Variants:** the Sentry `environment` is the variant, so every dashboard can be split with environment:baseline vs environment:fixed.
- **Where I looked:** **Dashboards → AI Agents** (Overview, Models with its Token Types and Model Cost widgets, Tools), the **AI Spans** view of each trace, and **Conversations**.

Independently of Sentry, the harness records every call's usage in CSV files. A script (`verify_sentry_run.py`) then reads the spans back from Sentry's API and compares them call by call: **28/28 sessions match exactly** on input, cached and output tokens, span counts, tool errors, conversation IDs and cost.

## What the Traces Showed

### 1. How the agent performs

At first glance both variants look identical: same model, same number of model calls, same tools, same kind of answers, and about the same input tokens per session. Token totals alone would never flag this. Per session (mean of 9):

| | Baseline | Fixed |
|---|---:|---:|
| Model calls | 15.0 | 15.0 |
| Input tokens | 110,830 | 114,863 |
| Output tokens | 3,714 | 3,698 |
| Tool calls / errors | 7.0 / 1.0 | 7.0 / 1.0 |

### 2. What went wrong

The difference is in one attribute. On baseline chat spans, `gen_ai.usage.cache_read.input_tokens` is missing, which means Gemini reported zero cached tokens. Open the span's system instructions and the cause is the first line: `Current time: ... | request_id: ...`, different on every turn. In the Models dashboard's **Token Types** widget, baseline is almost entirely uncached input.

Example: session 00, first model call of turn 2. Baseline sent **6,181 input tokens with 0 cached**. Fixed sent **6,619 with 4,044 cached**.

![Prompt-cache hit ratio per turn](./charts/cached_ratio_per_turn.png)

### 3. How I fixed it

Keep the system instruction byte-identical and move the dynamic context to the end of the user message, after everything that can be cached:

```diff
 def system_instruction(variant, ctx):
-    return request_header(ctx) + "\n\n" + HANDBOOK
+    return HANDBOOK

 def user_text(variant, text, ctx):
-    return text
+    return f"{text}\n\n<request_context>\n{request_header(ctx)}\n</request_context>"
```

The model still sees the time and request ID. It just sees them after the cacheable prefix. Results over 9 sessions per variant:

| Metric | Baseline | Fixed | Change |
|---|---:|---:|---:|
| Cache-hit ratio (cached / input tokens) | **0.6%** | **54.7%** | +54.1 pp |
| Calls with any cache hit | 1 / 135 | 116 / 135 | |
| Uncached input tokens | 991,458 | 468,047 | -52.8% |
| Cost per session (equivalent paid tier) | USD 0.04235 | USD 0.02673 | **-36.9%** |
| Sentry-computed cost, all sessions | USD 0.38118 | USD 0.24060 | |
| Per-call latency p50 / p95 | 2,196 / 10,553 ms | 2,864 / 9,854 ms | p50 +30.4% |
| Output tokens | 33,426 | 33,284 | -0.4% |

At paid-tier prices, that is about **USD 15.62 saved per 1,000 conversations** from one line, on the cheapest model in the family. Sentry's own cost attribute agrees with my calculation to the sixth decimal in every session.

![Cost per session](./charts/cost_per_session.png)

**Honest limits:**

- **Free-tier caching is undocumented.** Google's pricing page lists context caching for gemini-3.5-flash-lite on the Free tier as "Not available". The free-tier API still reported cached tokens, and that is what I measured. Implicit caching is best-effort: even the fixed variant caches in blocks of about 2,000 tokens and never reaches 100%.
- **Baseline is not exactly zero.** 1 of 135 baseline calls still got a partial cache hit (largest: 6,008 tokens). An unpaired baseline session excluded from the headline also had 1 hit(s) (largest: 6,015 tokens). Google does not document why. I report it as measured.
- **Retries and 503s.** Gemini returned 92 transient errors (mostly 503 'model is experiencing high demand') and 0 per-minute 429s; each was retried with capped back-off, logged, and left an error chat span in its trace. 1 request hit the daily free-tier quota (HTTP 429), which ended the run. 8 of 28 session attempts failed when errors outlasted the retry budget. A failed session was re-run once after a 60 s cool-down; sessions still missing were topped up by a second, supplementary run, and any session left without a partner is excluded from the headline (2 completed baseline sessions). Every attempt, failed or excluded, is in the evidence table with its trace link. The main run allowed 5 retries per call; the supplementary run (18:03 WAT) allowed 8 because of the 503 storm. Same model, prompts and settings otherwise. Latency covers the calls of the paired sessions; retry back-off and pacing waits are excluded and reported separately. I don't claim a latency win: under this load the fixed variant's median call was slower, and the fix is about price.
- **Equivalent cost, not money spent.** The run used the free tier and cost nothing. Dollar figures apply the paid Standard-tier prices (input 0.30, cached 0.03, output 2.50 USD per 1M tokens, fetched 2026-12-16) to the measured tokens.
- **It is a demo.** The shop, orders and policies are fake, and the user turns are scripted. The model's replies and tool choices are real and vary from run to run.

## Traces and Screenshots

All 28 sessions, with trace links, conversation IDs, tokens and Sentry-vs-local cost, are in the evidence table (evidence.md in the repo). The screenshots use session 00, the first pair of the run, not a hand-picked one.

- Baseline session 00: [d5f6fd99f2914d259abde86eb5a687a3](https://individual-es.sentry.io/explore/traces/trace/d5f6fd99f2914d259abde86eb5a687a3), conversation `cb-baseline-00-be0668b1`
- Fixed session 00: [c29fdaf2dd2d42efa83d22039e446450](https://individual-es.sentry.io/explore/traces/trace/c29fdaf2dd2d42efa83d22039e446450), conversation `cb-fixed-00-71b6abdc`

![SCREENSHOT 1: Dashboards → AI Agents → Overview for the run window](TODO)
*Overview dashboard, date range 2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC: Agent Runs, LLM Calls, Tokens Used and the traces table with the Total Cost column. Baseline traces cost more for the same work.*

![SCREENSHOT 2: Models dashboard, Token Types, environment:baseline](TODO)
*Models dashboard filtered to environment:baseline: the Token Types widget is almost all plain input tokens.*

![SCREENSHOT 3: Models dashboard, Token Types, environment:fixed](TODO)
*The same widget filtered to environment:fixed: cached input is 54.7% of all input.*

![Input vs cached tokens per call, the twin of the Token Types widget](./charts/tokens_per_call.png)

![SCREENSHOT 4: Baseline trace, AI Spans view](TODO)
*Trace `d5f6fd99f2914d259abde86eb5a687a3`: support_session → 8 invoke_agent spans → chat and execute_tool spans.*

![SCREENSHOT 5: Baseline chat span attributes](TODO)
*A baseline chat span (turn 2): `gen_ai.usage.input_tokens` = 6,181 and no `cache_read` attribute; `gen_ai.system_instructions` starts with 'Current time: ...'.*

![SCREENSHOT 6: Fixed chat span attributes](TODO)
*The same call in the fixed trace `c29fdaf2dd2d42efa83d22039e446450`: `gen_ai.usage.cache_read.input_tokens` = 4,044 of 6,619; the system instructions start with the handbook title.*

![Per-call latency](./charts/latency_per_call.png)

## Bonus

**Conversations.** Each session has a `gen_ai.conversation.id` such as `cb-baseline-00-be0668b1` and `cb-fixed-00-71b6abdc`. In **Explore → Agents → Conversations** the two variants sit side by side with their message count, errors and cost, and each detail page replays the full chat, tool calls included.

![SCREENSHOT 7: Explore → Agents → Conversations list, run window](TODO)
*Conversations list for the run window: 28 conversations (20 completed, 8 failed attempts); compare the Cost column of a cb-baseline-* row with a cb-fixed-* row.*

**A broken tool call.** On turn 5 the customer asks about `KC-99999`, an order that does not exist. `lookup_order` fails with `order_not_found`, and the `execute_tool` span turns red (once in every completed session; 22 failed `lookup_order` spans across all 28 traces of the run). The Tools dashboard counts it as a Tool Error. In the conversation transcript the failed call is styled as an error, followed by the model asking the customer to check the number. On turn 6 the customer corrects it to `KC-10533`.

![SCREENSHOT 8: Failed lookup_order span / Conversation transcript](TODO)
*Conversation `cb-baseline-00-be0668b1`, Transcript tab: the `lookup_order` row with arguments `{"order_id": "KC-99999"}` and result `order_not_found` in error styling.*

**Wasted tokens.** The waste is the uncached input: baseline re-sent 991,458 tokens at full price versus 468,047 for fixed. That is about **58,157 tokens per conversation** paid at 10x the cached rate for nothing. The waste lives in the input tokens; output tokens barely change (-0.4%). Sentry already splits input from cached tokens, so an alert on cache_read / input for a prompt that should be static would catch this regression the day it ships.

<!-- Don't forget to add a cover image if you want! -->
