# Cache Breaker

**One timestamp at the top of a system prompt silently turns off provider prompt caching (OpenAI and Gemini implicit caching).**
Nothing errors, the answers look the same, and the bill goes up. This repo reproduces that
bug in a realistic multi-turn support agent, makes it visible with
[Sentry Agent Tracing](https://docs.sentry.io/product/insights/ai/agents/), fixes it, and
measures the difference.

Built for the Sentry Agent Tracing Challenge.

## The agent

"Kes", the support agent of **Kestrel Cycles** (a fictional bike shop), built with the
OpenAI Agents SDK (`Agent(name="Kestrel Support Agent")`):

- a ~2,245-token static policy handbook as system instructions (well over OpenAI's
  1,024-token caching minimum), including a tool usage guide;
- 4 tools backed by deterministic local data: `lookup_order`, `check_refund_eligibility`, `search_kb`, `create_ticket`;
- a scripted 8-turn customer conversation (missing parcel, wrong-size helmet refund, a
  mistyped order number that makes `lookup_order` fail, two tickets, a summary).

## The two variants

| | System instructions | Dynamic context (time, request ID) |
|---|---|---|
| **baseline** | `Current time: 2026-12-16T14:14:54+00:00 | request_id: <uuid>` + handbook | first line of the system prompt, re-rendered on every model call |
| **fixed** | handbook only, byte-identical on every call | appended to the end of the user message in a `<request_context>` block |

Everything else is identical: model string, temperature (0.2), tools, script, and an
explicit `prompt_cache_key` (the same value for both variants). See `cache_breaker/agent.py`.

## Instrumentation

- `sentry_sdk.init(traces_sample_rate=1.0, environment="baseline"|"fixed", release="cache-breaker@0.1.0", data_collection={"gen_ai": {"inputs": True, "outputs": True}})`.
  In SDK 3.x `data_collection` replaces `send_default_pii` for recording prompts and outputs.
- The SDK's OpenAI Agents integration is auto-enabled and emits `gen_ai.invoke_agent` (one per turn),
  `gen_ai.chat` (one per model call) and `gen_ai.execute_tool` spans. Chat spans carry
  `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`
  (cached tokens are a subset of input tokens), the system instructions and the messages.
- Each session is one trace: a root `support_session <variant>` span, `new_trace()` before each session,
  and `sentry_sdk.ai.set_conversation_id(session_id)` so all 8 turns show up as one Conversation.
- The root span also gets `cache_breaker.*` session totals (input, cached, output tokens, cost).

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt     # or requirements.txt

# 1) No keys needed: MOCK run (fake model + simulated prefix cache), Sentry envelopes
#    captured to a local file, then checked span by span.
./scripts/mock.sh            # or: make mock

# 2) Real runs (needs both secrets)
export SENTRY_DSN=...        # Sentry > Project Settings > Client Keys (DSN)
                             # or put it in .env (gitignored); used when the env var is unset
export OPENAI_API_KEY=...
./scripts/smoke.sh           # 1 session per variant (or: make smoke)
./scripts/experiment.sh      # 10 sessions x 8 turns per variant (or: make experiment)
```

Direct commands:

```bash
.venv/bin/python -m cache_breaker.experiment --sessions 10 [--variant baseline|fixed|both] [--model gpt-4.1-mini]
.venv/bin/python -m cache_breaker.report results/real/<run_id>     # or --latest
.venv/bin/python -m cache_breaker.verify_spans results/mock/<run_id>  # local-capture runs only
```

Sessions alternate baseline/fixed (B, F, B, F, ...) so load or time-of-day drift affects both
variants equally.

## Outputs (`results/<real|mock>/<run_id>/`)

| File | Contents |
|---|---|
| `calls.csv` | one row per model call: input / cached / cache-write / output tokens, latency, cost, response ID, trace ID |
| `turns.csv` | one row per user turn: tokens, cache ratio, latency, tool calls, tool errors, cost |
| `sessions.csv` | one row per session with its **Sentry trace ID** and conversation ID |
| `results.json`, `run_meta.json` | everything above plus model, SDK versions, prices source, handbook size |
| `report.md`, `summary.json`, `charts/*.png` | baseline-vs-fixed table, per-turn cache ratio, trace ID table, charts |

All token numbers come straight from the OpenAI response `usage` (via Agents SDK
`RunHooks.on_llm_end`), not from Sentry, so they can be cross-checked against the spans.

## Verifying the evidence

1. Open a trace ID from `sessions.csv` in Sentry (`https://<org>.sentry.io/explore/traces/trace/<trace_id>`).
2. Each `chat gpt-4.1-mini` span's `gen_ai.usage.cache_read.input_tokens` matches the
   `cached_tokens` column of `calls.csv` for that call (same order).
3. In baseline traces, the span's system instructions start with a different
   `Current time: ... | request_id: ...` line on every turn; in fixed traces they never change.
4. Filter the AI Agents dashboard by `environment:baseline` vs `environment:fixed`.

## Cost model

`cache_breaker/pricing.py` holds the Standard-tier prices (USD per 1M tokens) from
https://developers.openai.com/api/docs/pricing, fetched 2026-12-16:

| Model | Input | Cached input | Output |
|---|---:|---:|---:|
| gpt-4.1-mini | 0.40 | 0.10 | 1.60 |
| gpt-4o-mini | 0.15 | 0.075 | 0.60 |

cost = (input − cached) × input price + cached × cached price + output × output price.

## Sentry account setup

- Project: `cache-breaker-agent` (Python) in org `individual-es`. The DSN lives in `.env` (gitignored) or `SENTRY_DSN`.
- `.venv/bin/python scripts/verify_sentry.py` raises one identifiable test error
  (`SentryVerificationError: Sentry test error <timestamp>`) through the app's own `init_sentry()`,
  inside an instrumented `verification_session` span, environment `verification`.
- `.venv/bin/python -m cache_breaker.experiment --mock --sessions 1 --sentry real` sends MOCK
  agent traces (environments `mock-baseline` / `mock-fixed`, model `mock/gpt-4.1-mini`) to the real project.
- Sentry Logs: SDK 3.x sends logs by default. Each run writes one structured summary log per
  variant via `sentry_sdk.logger`; stdlib `logging` records at WARNING+ are forwarded too.

## Mock mode

`--mock` swaps in `cache_breaker/mock_model.py`: a fake model that follows the scripted
tool plan and simulates prefix caching (1,024-token minimum, 128-token steps). Mock runs write to
`results/mock/`, use Sentry environments `mock-baseline`/`mock-fixed`, report model
`mock/<model>`, and are watermarked **MOCK DATA** in reports and charts. **Mock numbers are not
results.** The mock's latency is ~20 ms per call, so in mock baseline the two model calls inside one
turn often share the same wall-clock second and hit the cache; with real latency this happens less.

## Layout

```
cache_breaker/
  agent.py           # the two variants (the only difference between them)
  handbook.py        # static system prompt
  tools.py, data.py  # 4 tools + deterministic fake data
  conversation.py    # scripted 8 turns
  context.py         # per-session metrics collected from model responses and tools
  instrumentation.py # sentry_sdk.init (real / local capture / off)
  experiment.py      # runner -> CSV/JSON
  report.py          # markdown table + charts
  verify_spans.py    # checks locally captured Sentry spans against the CSVs
  mock_model.py      # MOCK model for keyless testing
  pricing.py         # price table with source URL and fetch date
scripts/             # mock.sh, smoke.sh, experiment.sh
```


## Gemini provider (default)

The default provider is now Google Gemini (`--provider gemini`), run on a free-tier AI Studio key
(`GEMINI_API_KEY`). OpenAI stays selectable with `--provider openai`. Mock mode works for both.

- **Model:** `gemini-3.5-flash-lite` (thinking_level `low`, same for both variants). `gemini-4-hydrogen` and
  `gemini-3.8-flash` were tried first, but both hit the free tier's daily limit of 20 requests per day per model
  (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). Flash-Lite's free tier allows 15 requests per minute
  (`GenerateRequestsPerMinutePerProjectPerModel-FreeTier`, limit 15, seen in a live 429).
- **Implicit caching:** enabled by default. Gemini 3 models need at least 4,096 input tokens
  (https://ai.google.dev/gemini-api/docs/caching, fetched 2026-12-16). The handbook was extended to 4,295 o200k
  tokens, and live requests start at about 5,100 prompt tokens. Cached tokens come from
  `usage_metadata.cached_content_token_count`. Note that the pricing page lists "Context caching" for
  gemini-3.5-flash-lite on the Free tier as "Not available", yet the free-tier API did report cached tokens.
- **Integration:** google-genai SDK. Sentry's `GoogleGenAIIntegration` creates one `gen_ai.chat` span per
  `generate_content` call (`gen_ai.provider.name=gcp.gemini`, usage including cache_read when non-zero, and
  `gen_ai.cost.*`). The custom loop in `cache_breaker/gemini_agent.py` adds `gen_ai.invoke_agent` (one per
  turn) and `gen_ai.execute_tool` spans by hand. Automatic function calling is disabled so the loop runs the tools.
- **Variants:** baseline puts `Current time ... | request_id ...` at the start of `system_instruction`.
  Fixed keeps `system_instruction` as the handbook only and appends the dynamic context to the user message.
- **Reliability:** every request has a hard timeout (`CB_GEMINI_TIMEOUT_MS`, default 120000 ms), and the SDK's own
  retries are disabled (`retry_options.attempts=1`). All retries happen in the harness: at most 5, each wait capped
  at 60 s, and each retry is logged to stdout (`[429]` / `[transient]`). A daily-quota 429 stops the run instead of
  sleeping. Every request and its result are logged (`[call]` / `[ok]`). If a run fails, completed sessions and the
  retry log are saved to `partial_failure.json`.
- **Prices** (paid Standard tier, USD per 1M tokens, used for equivalent cost): gemini-3.5-flash-lite input 0.30,
  cached input 0.03, output 2.50 (https://ai.google.dev/gemini-api/docs/pricing, fetched 2026-12-16).

```bash
./scripts/smoke.sh gemini        # 1 session per variant, real Sentry
./scripts/mock.sh 2 gemini
.venv/bin/python -m cache_breaker.experiment --provider gemini --model gemini-3.5-flash-lite --sessions 1 --sentry real
```
