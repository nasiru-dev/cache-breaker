---
title: The Timestamp That Ate My Cache: Sentry traces showed 0.6% cache hits, a one-line fix made my Gemini agent 37% cheaper
published: false
tags: devchallenge, sentrychallenge
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

The most expensive AI bugs don't throw 500s. The agent answers politely, the tool calls that fail are the expected ones, and the token totals look normal. Meanwhile the prompt cache is quietly at 0.6%.

That is what happened to Kes, the support agent in this entry. A single line at the top of its system prompt, a timestamp and a request ID, stopped Gemini from reusing the cached handbook. Nothing in the answers gave it away.

Sentry's agent traces did. This post follows that trail: from the dashboards, to one chat span, to the first line of the system prompt, and then to the one-line fix and what it changed.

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

I ran both variants as a controlled experiment: **9 sessions each, 8 turns per session, 270 real model calls**, alternating baseline and fixed sessions so that time of day and server load hit both equally. The target was 10 per variant: 503 errors broke several sessions, and the free tier's daily request quota ran out before the last re-run could finish, so N = 9 complete pairs (every failed attempt is listed in the evidence).

## Demo

<!-- TODO: upload submission/demo/cache_breaker_demo.mp4 and paste its YouTube / Loom link on its own line here so DEV embeds it. -->
**VIDEO: TODO (link)**

<!-- Upload this file to YouTube or Loom, then put the link above: submission/demo/cache_breaker_demo.mp4 (89.1 s, 1920x1080, H.264, silent). It is built from the 14 s terminal replay plus real browser captures of the Sentry UI with slow zooms, burned-in captions and a "Real Sentry data · captured from browser" label. In order: the replay; the baseline trace; the baseline and fixed chat spans; the baseline and fixed Model Details dashboards; the Explore breakdown of cache-read tokens by environment; the conversation with the failed lookup_order for KC-99999; the per-environment cached-token alerts; and the end card. -->

Terminal replay of the real smoke run (2026-12-16, 17:03 WAT). The lines are the unedited stdout of that run; only the timing is compressed:

![Terminal replay of a real smoke run: baseline calls show cached=None, fixed calls show cached=4,000-8,000 tokens](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/demo/smoke_replay.gif)

## Code

Repository: [github.com/nasiru-dev/cache-breaker](https://github.com/nasiru-dev/cache-breaker) (MIT). A mock mode runs without any API key and checks the Sentry spans locally.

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
- **Where I looked:** the prebuilt **AI Agents Overview**, **AI Agents Model Details** (Token Types and Model Cost widgets) and **AI Agents Tool Details** dashboards, the **Agent Activity** tab of each trace, and **Explore → Agents** (Conversations).

Independently of Sentry, the harness records every call's usage in CSV files. A script (`verify_sentry_run.py`) then reads the spans back from Sentry's API and compares them call by call: **28/28 sessions match exactly** on input, cached and output tokens, span counts, tool errors, conversation IDs and cost.

### Following the clues

With both variants traced, the trail went like this. The screenshots use session 00, the first pair of the run, not a hand-picked one.

**Clue 1: the dashboards.** The AI Agents Overview for the run window looks unremarkable: model calls, tokens, a traces table.

![AI Agents Overview dashboard for the run window](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/01-agents-overview.png)
*AI Agents Overview, 2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 16:10 to 17:10 UTC, all environments: **435 LLM Calls**, **2,576,386 Tokens Used**, and the traces table with spans, errors, LLM calls, tool calls, tokens and total cost per trace. These totals cover all 28 session traces in the window, including the 8 failed attempts. The headline numbers in the results table later in this post come from the 9 completed pairs only.*

Split by environment, the AI Agents Model Details dashboards tell a different story. Input tokens are about the same in both environments, but cached input tokens are near zero for baseline and a large share for fixed. An Explore query that sums cache-read tokens by environment shows the same gap.

![AI Agents Model Details, environment baseline](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/02-models-baseline.png)
*AI Agents Model Details, environment:baseline: Token Types shows Input Tokens **1,221,083**, Cached Input Tokens **12,023** (1.0%) and Output Tokens 40,795; Model Cost **$0.465**; the Models table shows 202 requests and 36 errors. These are window totals for all 13 baseline traces: the 9 completed pairs (997,466 input, 6,008 cached, USD 0.38118), plus 2 completed baseline sessions with no fixed partner (218,485 input, 6,015 cached) and 2 failed attempts (5,132 input). The 9 pairs alone give **0.6%** cached.*

![AI Agents Model Details, environment fixed](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/03-models-fixed.png)
*AI Agents Model Details, environment:fixed: Token Types shows Input Tokens **1,273,505**, Cached Input Tokens **690,746** (54.2%) and Output Tokens 41,003; Model Cost **$0.298**; the Models table shows 233 requests and 63 errors. These totals cover all 15 fixed traces, including 6 failed attempts (239,736 input, 125,024 cached). The 9 completed pairs alone give 1,033,769 input, 565,722 cached (**54.7%**) and USD 0.24060. See the reconciliation below.*

![Explore query: sum of cache-read tokens by environment](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/12-explore-cache-read.png)
*Explore → Traces, query `span.op:gen_ai.chat`, sum of `gen_ai.usage.cache_read.input_tokens` grouped by environment: **690K** for fixed vs **12K** for baseline. These are the same window totals as the two Model Details shots (690,746 vs 12,023).*

![Explore, gen_ai.chat spans, Dec 16, 4:10 PM to 5:10 PM UTC, grouped by environment: sum of input tokens is 1.2M for both; sum of cache-read tokens is 690K for fixed and 12K for baseline (the table rounds; exact values 690,746 and 12,023).](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/15-explore-cache-by-environment.png)

**Clue 2: one chat span.** I opened baseline session 00 and went to its first chat span of turn 2. Its attributes show the input tokens, but `gen_ai.usage.cache_read.input_tokens` is missing, which means Gemini served none of this prompt from cache.

![Baseline trace d5f6fd99, Agent Activity tab](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/04-baseline-trace-ai-spans.png)
*Baseline trace `d5f6fd99f2914d259abde86eb5a687a3`, **Agent Activity** tab: `Kestrel Support Agent` (`gen_ai.invoke_agent`) turns containing `gemini-3.5-flash-lite chat` and tool spans. The first chat span is selected, and its System panel starts with `Current time: 2026-12-16T16:11:00+00:00 | request_id: ...`.*

![Baseline trace, full trace waterfall with HTTP calls](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/10-full-trace-http.png)
*The same baseline trace in the **Waterfall** view (root duration 1.22 min): under each chat span sits the `http.client` span for the `POST .../gemini-3.5-flash-lite:generateContent` request, and the `gen_ai.execute_tool` spans sit under the invoke_agent spans, including the red failed `lookup_order`.*

![Baseline chat span attributes, tokens filter](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/05-baseline-chat-attrs.png)
*Baseline trace, turn 2, first chat span (`a7d9be94ace6760b`), Attributes filtered to "tokens": `gen_ai.usage.input_tokens` = **6,181**, output 242, reasoning 115, and **no `gen_ai.usage.cache_read.input_tokens`**, so Gemini served none of this prompt from cache. The span header reads "0% faster than avg, 3.67x" (a 3.67 s call).*

**Clue 3: the first line of the system prompt.** The same span's Input tab shows the system instructions, and they start with `Current time: ... | request_id: ...`. That line changes on every call, so no two requests share a cacheable prefix.

![Baseline chat span system instructions](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/05b-baseline-chat-system-instructions.png)
*The same baseline span, Input tab: the system instructions start with `Current time: 2026-12-16T16:11:11+00:00 | request_id: 50160f94-...`, followed by the handbook. This first line changes on every call, so no two requests share a cacheable prefix.*

**The fix: move the line.** Keep the system instruction byte-identical and move the dynamic context to the end of the user message, after everything that can be cached:

```diff
 def system_instruction(variant, ctx):
-    return request_header(ctx) + "\n\n" + HANDBOOK
+    return HANDBOOK

 def user_text(variant, text, ctx):
-    return text
+    return f"{text}\n\n<request_context>\n{request_header(ctx)}\n</request_context>"
```

The model still sees the time and request ID. It just sees them after the cacheable prefix.

**Clue 4: the same span after the fix.** In fixed session 00, the matching turn-2 chat span now carries `gen_ai.usage.cache_read.input_tokens` = **4,044** of **6,619** input tokens. The baseline span sent **6,181 input tokens with 0 cached**. The fixed span's system instructions start directly with the handbook.

![Fixed chat span attributes, tokens filter](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/06-fixed-chat-attrs.png)
*Fixed trace `c29fdaf2dd2d42efa83d22039e446450`, turn 2, first chat span (`9f3c373fc755d361`), Attributes filtered to "tokens": `gen_ai.usage.input_tokens` = **6,619** and `gen_ai.usage.cache_read.input_tokens` = **4,044** (61.1%). The span header reads "90% faster than avg, 3.87x".*

![Fixed chat span system instructions](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/06b-fixed-chat-system-instructions.png)
*The same fixed span, Input tab: the system instructions start directly with `Kestrel Cycles - Customer Support Agent Handbook (v7.3)`. The timestamp and request ID now arrive later, in the user message, so the prefix is stable.*

## What the Traces Showed

### 1. How the agent performs

At first glance both variants look identical: same model, same number of model calls, same tools, same kind of answers, and about the same input tokens per session. Token totals alone would never flag this. Per session (mean of 9):

| | Baseline | Fixed |
|---|---:|---:|
| Model calls | 15.0 | 15.0 |
| Input tokens | 110,830 | 114,863 |
| Output tokens | 3,714 | 3,698 |
| Tool calls / errors | 7.0 / 1.0 | 7.0 / 1.0 |

**Did the fix change the answers?** I checked afterwards, without re-running anything: Sentry stores each chat span's output (`gen_ai.output.messages`), so I pulled the final reply of every turn of the 9 paired sessions from Sentry and scored it against a short checklist. The checks were: the order status matches the `lookup_order` result, refund handling follows the policy, the KC-99999 typo is caught and the agent asks for the right number, no invented order data, and tone. Most of this is deterministic comparison with the tool results recorded on the tool spans; the rest is a rubric read of all 144 replies. Both variants passed all five checks in all 9 sessions (45 of 45 checks each), and both made the same tool calls. The small slips cut both ways: a recap shortened the refund timing in 3 baseline sessions and 1 fixed one, and the fixed sessions more often used the customer's first name, which the handbook allows only if the customer gave it. This is one scripted conversation, so it shows the fix did not break these answers, not that quality is identical in general. Details: "Answer quality: baseline vs fixed" in evidence.md; the replies are in submission/quality/.

Across the 9 sessions per variant, the cached share went from **0.6%** to **54.7%**, and the cost per session fell by **36.9%** (95% CI -40.6% to -32.7%). Uncached input tokens fell by **52.8%**. The full comparison is in "3. How I fixed it" below.


### 2. What went wrong

The difference is in one attribute. On baseline chat spans, `gen_ai.usage.cache_read.input_tokens` is missing, which means Gemini reported zero cached tokens. Open the span's system instructions and the cause is the first line: `Current time: ... | request_id: ...`, different on every turn. In the Models dashboard's **Token Types** widget, baseline is almost entirely uncached input.

Example: session 00, first model call of turn 2. Baseline sent **6,181 input tokens with 0 cached**. Fixed sent **6,619 with 4,044 cached**. The screenshots of both spans are in "Following the clues" above.

![Prompt-cache hit ratio per turn](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/charts/cached_ratio_per_turn.png)

### 3. How I fixed it

The fix is the one shown above: the system instruction is just the handbook, and the timestamp and request ID move to the end of the user message. Results over 9 sessions per variant:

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

A paired bootstrap over the 9 pairs (10,000 resamples) puts the 95% CI for the cost change at -40.6% to -32.7% (USD -0.01783 to -0.01338 per session), for the uncached-input change at -56.4% to -49.2%, and for the cached-share difference at +51.0 to +57.4 percentage points; N = 9 is small, so these intervals only reflect variation among these sessions.

![Cost per session](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/charts/cost_per_session.png)

**Honest limits:**

- **Free-tier caching is undocumented.** Google's pricing page lists context caching for gemini-3.5-flash-lite on the Free tier as "Not available". The free-tier API still reported cached tokens, and that is what I measured. So the cache reads in these traces, such as `gen_ai.usage.cache_read.input_tokens` = 4,044 of 6,619 on the fixed turn-2 span, are Gemini implicit caching that did show up on this free tier. Implicit caching is best-effort: even the fixed variant caches in blocks of about 2,000 tokens and never reaches 100%.
- **Baseline is not exactly zero.** 1 of 135 baseline calls still got a partial cache hit (largest: 6,008 tokens). An unpaired baseline session excluded from the headline also had 1 cache hit (6,015 tokens). Google does not document why. I report it as measured.
- **Retries and 503s.** Gemini returned 92 transient errors (mostly 503 'model is experiencing high demand') and 0 per-minute 429s; each was retried with capped back-off, logged, and left an error chat span in its trace. 1 request hit the daily free-tier quota (HTTP 429), which ended the run. 8 of 28 session attempts failed when errors outlasted the retry budget. A failed session was re-run once after a 60 s cool-down; sessions still missing were topped up by a second, supplementary run, and any session left without a partner is excluded from the headline (2 completed baseline sessions). Every attempt, failed or excluded, is in the evidence table with its trace ID. The main run allowed 5 retries per call; the supplementary run (18:03 WAT) allowed 8 because of the 503 storm. Same model, prompts and settings otherwise. Latency covers the calls of the paired sessions; retry back-off and pacing waits are excluded and reported separately. I don't claim a latency win: under this load the fixed variant's median call was slower, and the fix is about price.
- **Equivalent cost, not money spent.** The run used the free tier and cost nothing. Dollar figures apply the paid Standard-tier prices (input 0.30, cached 0.03, output 2.50 USD per 1M tokens, fetched 2026-12-16) to the measured tokens.
- **It is a demo.** The shop, orders and policies are fake, and the user turns are scripted. The model's replies and tool choices are real and vary from run to run.

## Traces and Screenshots

<!-- DEV NOTE: upload every image in this post (screenshots/*.png, charts/*.png, demo/smoke_replay.gif) to DEV's image uploader and replace each relative path (./screenshots/..., ./charts/..., ./demo/...) with the uploaded URL. Relative paths will not render in the published post. -->

All 28 sessions, with trace IDs, conversation IDs, tokens and Sentry-vs-local cost, are in the evidence table (evidence.md in the repo). The screenshots use session 00, the first pair of the run, not a hand-picked one.

The Sentry org is private, so the trace IDs are listed as plain IDs, not links. They are there so readers can match them to the screenshots in this post and to `results/real/20261216-181019-combined/sessions.csv` in the repo. Every claim in this post is backed by a screenshot or a file in the repo.

- Baseline session 00: trace `d5f6fd99f2914d259abde86eb5a687a3`, conversation `cb-baseline-00-be0668b1`
- Fixed session 00: trace `c29fdaf2dd2d42efa83d22039e446450`, conversation `cb-fixed-00-71b6abdc`

The screenshots are placed with each clue in "How I Traced My Agent with Sentry", and with the conversations, tool error, retries and alerts in "Bonus". The two charts below show input against cached tokens per call, and per-call latency.

![Input vs cached tokens per call](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/charts/tokens_per_call.png)

![Per-call latency](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/charts/latency_per_call.png)

**Why the dashboards show bigger totals than the table.** The dashboards count every span in the time window, so they include the 8 failed attempts and the 2 completed baseline sessions that had no fixed partner. Summing Sentry's spans trace by trace through the API reproduces the dashboard totals exactly:

| Model Details, run window | Baseline | Fixed |
|---|---:|---:|
| 9 completed pairs (headline) | 997,466 input / 6,008 cached | 1,033,769 input / 565,722 cached |
| + completed, no partner | 218,485 / 6,015 (2 sessions) | none |
| + failed attempts | 5,132 / 0 (2 attempts) | 239,736 / 125,024 (6 attempts) |
| = dashboard | 1,221,083 / 12,023 | 1,273,505 / 690,746 |

For the last failed fixed attempt, one successful call (7,986 input tokens, 4,004 of them cached) finished at exactly 17:10:00 UTC and falls outside the window. The dashboard therefore counts one fewer successful call for that attempt than the local log.

## Bonus

**Conversations.** Each session has a `gen_ai.conversation.id` such as `cb-baseline-00-be0668b1` and `cb-fixed-00-71b6abdc`. In **Explore → Agents → Conversations** the two variants sit side by side with their message count, errors and cost, and each detail page replays the full chat, tool calls included.

![Explore → Agents conversations list, run window](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/07-conversations-list.png)
*Explore → Agents, conversations list for the run window: each row is one conversation with its duration, LLM calls, traces/errors, cost and tools. Visible rows include `cb-baseline-00-be0668b1` (15 LLM calls, cost $0.0397) and `cb-fixed-00-71b6abdc` (cost $0.025), and some rows show cost <$0.01 (failed attempts). The supplementary run reused session indexes, so IDs such as `cb-fixed-00-51c408c1` and `cb-fixed-00-71b6abdc` are different sessions; the suffix makes each ID unique.*

**A broken tool call.** On turn 5 the customer asks about `KC-99999`, an order that does not exist. `lookup_order` fails with `order_not_found`, and the `execute_tool` span turns red (once in every completed session; 22 failed `lookup_order` spans across all 28 traces of the run). The AI Agents Tool Details dashboard counts it as a Tool Error. In the conversation transcript the failed call is styled as an error, followed by the model asking the customer to check the number. On turn 6 the customer corrects it to `KC-10533`.

![Conversation cb-baseline-00-be0668b1 transcript with the failed lookup_order](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/08-conversation-tool-error.png)
*Conversation `cb-baseline-00-be0668b1` (Dec 16, 5:11 PM WAT; header: LLM Calls 15, Tokens 109K, Cost $0.0397, Traces 1, Errors 1), Transcript tab: the customer asks "Can you also check KC-99999?", `lookup_order` with `order_id: "KC-99999"` is shown in red as failed, the agent asks the customer to double-check the number, and after "Sorry, typo. It's KC-10533." `lookup_order` succeeds.*

![AI Agents Tool Details dashboard](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/09-agents-tools.png)
*AI Agents Tool Details, run window, all environments: **Tool Calls 162** (`lookup_order` 92, `create_ticket` 47, `check_refund_eligibility` 23) and **Tool Errors 22**, all of them `lookup_order`. That is one per completed session (20) plus 2 in failed attempts that got past turn 5.*

**Retries are visible too.** The 503 storm shows up in Issues as one issue, `CACHE-BREAKER-AGENT-3` (ServerError, "This model is currently experiencing high demand"), with **99 events** in the run window: 97 "high demand" and 2 "Deadline expired" errors. Each one is an error `gen_ai.chat` span, which matches the 36 baseline + 63 fixed error chat spans in the window. The daily-quota 429 that ended the supplementary run came just after 17:10 UTC, so it is outside this window.

![Issues feed, run window](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/11-issues.png)
*Issues, run window: one issue, `CACHE-BREAKER-AGENT-3` ServerError "This model is currently experiencing high demand", 99 events.*

**Wasted tokens.** The waste is the uncached input: baseline re-sent 991,458 tokens at full price versus 468,047 for fixed. That is about **58,157 tokens per conversation** paid at 10x the cached rate for nothing. The waste lives in the input tokens; output tokens barely change (-0.4%). Sentry already splits input from cached tokens (see the Explore query above). After the runs, I set up two Sentry metric alerts, one per environment: "Cache Breaker: prompt-cache hit below 20% (baseline)" on the `baseline` environment and "Cache Breaker: prompt-cache hit below 20% (fixed)" on the `fixed` environment. Both watch `gen_ai.chat` spans over a 1-hour window. Sentry's span metric alerts do not support equations, so they cannot compute cache_read / input directly. Instead each fires when the **sum of cached input tokens** in its environment falls below 250,000, a stand-in for 20% at this traffic level, since each environment logged about 1.2M input tokens in the run hour. The alerts were created after the runs and cannot evaluate the past, so I checked them retroactively with the same query: in the run hour the cached-token sum was 12,023 for baseline (below 250,000, would fire) and 690,746 for fixed (above, would not). Details in evidence.md.

In production you'd pair a sum-based alert like this with a minimum-traffic condition, or use a ratio once span alerts support equations. Both alerts are currently open only because the project is idle: with no agent traffic, the hourly cached-token sum is 0, which is below 250,000.

![Monitor 11307334, "Cache Breaker: prompt-cache hit below 20% (baseline)": environment baseline, sum of cached input tokens on gen_ai.chat spans, 1 hour interval, high below 250000. Its issue CACHE-BREAKER-AGENT-5 is ongoing; it opened Dec 17, 4:47 PM while the monitor still covered all environments, and the project has had no agent traffic since the runs.](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/13-alert-baseline.png)

![Monitor 11307431, "Cache Breaker: prompt-cache hit below 20% (fixed)": same definition, environment fixed. The chart shows the cached-token spike from the Dec 16 fixed run above the 250000 line, then the drop to 0 once traffic stopped. Its issue CACHE-BREAKER-AGENT-6 is ongoing, opened Dec 17, 4:57 PM.](https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/screenshots/14-alert-fixed.png)

### A checklist for your own agents

1. **Nothing per-request in the first tokens of the prompt.** Keep timestamps, request IDs, user names and session data out of the start of the system instruction. Put them at the end of the user message instead.
2. **Check `gen_ai.usage.cache_read.input_tokens` on your `gen_ai.chat` spans.** If a prompt that should be static shows no cache reads, open the span's input and look at its first line.
3. **Alert on it.** Watch cached input tokens per environment, so a prompt change that breaks the cache shows up as an issue instead of only on the bill. Remember that a sum-based stand-in also fires when traffic is idle.

<!-- Don't forget to add a cover image if you want! -->
