# Cache Breaker

**One timestamp at the top of a system prompt silently switches off prompt caching.** Nothing errors,
the answers look the same, the token totals look normal, and the bill goes up. This repo reproduces that
bug in a realistic multi-turn support agent, makes it visible with
[Sentry Agent Tracing](https://docs.sentry.io/product/insights/ai/agents/), fixes it with one line, and
measures the difference with real API calls.

Built for the Sentry Agent Tracing Challenge. MIT licensed.

<!-- RESULTS:START -->
## Results (real run)

Run `20261216-181019-combined`, 2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC: `gemini-3.5-flash-lite` on the Gemini free tier, 9 completed sessions per variant x 8 turns, variants alternated, 270 model calls. Every session is listed in `results/real/20261216-181019-combined/report.md`.

| Metric | Baseline | Fixed | Change |
|---|---:|---:|---:|
| Cache-hit ratio (cached / input tokens) | 0.6% | 54.7% | +54.1 pp |
| Calls with any cache hit | 1 / 135 | 116 / 135 | |
| Input tokens / uncached input tokens | 997,466 / 991,458 | 1,033,769 / 468,047 | uncached -52.8% |
| Cost per session, equivalent paid tier | USD 0.04235 | USD 0.02673 | -36.9% |
| Per-call latency p50 / p95 (retry waits excluded) | 2,196 / 10,553 ms | 2,864 / 9,854 ms | p50 +30.4% |
| Sessions whose spans in Sentry match the CSVs exactly | 13 / 13 | 15 / 15 | |

Retries: 92 x transient 5xx and 0 x per-minute 429, all logged and excluded from latency; 1 x daily-quota 429 ended the supplementary run. Failed session attempts: 8 of 28, all kept in the evidence. Costs apply paid-tier prices to the measured tokens; the run itself used the free tier. Caveats: free-tier implicit caching is best-effort and not documented for this model; the shop and the conversation are fake.

![Cache hit ratio per turn](results/real/20261216-181019-combined/charts/cached_ratio_per_turn.png)

![Input vs cached tokens per call](results/real/20261216-181019-combined/charts/tokens_per_call.png)

<!-- RESULTS:END -->

## The agent

"Kes", the support agent of **Kestrel Cycles** (a fictional bike shop):

- default provider **Google Gemini** (`gemini-3.5-flash-lite`, `google-genai` SDK) driven by a small custom tool loop
  (`cache_breaker/gemini_agent.py`); OpenAI (Agents SDK, `gpt-4.1-mini`) stays selectable with `--provider openai`;
- a 4,295-token static policy handbook as the system instruction (above Gemini 3's 4,096-token implicit-caching minimum);
- 4 tools backed by deterministic fake data: `lookup_order`, `check_refund_eligibility`, `search_kb`, `create_ticket`;
- a scripted 8-turn customer conversation (missing parcel, wrong-size helmet refund, a mistyped order number
  `KC-99999` that makes `lookup_order` fail, two tickets, a summary).

## The two variants

| | System instruction | Dynamic context (time, request ID) |
|---|---|---|
| **baseline** | `Current time: <iso> \| request_id: <uuid>` + handbook | first line of the system instruction, new on every turn |
| **fixed** | handbook only, byte-identical on every call | appended to the end of the user message in a `<request_context>` block |

Everything else is identical: model, temperature (0.2), thinking level (`low`), tools, script.
Gemini serialises tools, then the system instruction, then the conversation, and caches by prefix, so a
changing first line of the system instruction breaks the cache for everything after it.

## Instrumentation

- `sentry_sdk.init(traces_sample_rate=1.0, environment="baseline"|"fixed", release="cache-breaker@0.1.0", data_collection={"gen_ai": {"inputs": True, "outputs": True}}, integrations=[GoogleGenAIIntegration()])`.
- **Model calls:** Sentry's `GoogleGenAIIntegration` creates a `gen_ai.chat` span per `generate_content` call with
  `gen_ai.provider.name=gcp.gemini`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`,
  `gen_ai.usage.reasoning.output_tokens`, `gen_ai.usage.cache_read.input_tokens` (only when non-zero) and `gen_ai.cost.*`.
- **Agent turns and tools:** manual `gen_ai.invoke_agent` (one per turn) and `gen_ai.execute_tool` spans (arguments, result,
  status error on failure), following Sentry's manual agent instrumentation.
- **Sessions:** one trace per session (root span `support_session <variant>`); `sentry_sdk.ai.set_conversation_id(session_id)`
  so each session is a Conversation in Explore → Agents.
- Sentry Logs: one structured summary log per variant per run.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock.txt
cp .env.example .env          # SENTRY_DSN and GEMINI_API_KEY (both stay local; .env is gitignored)

./scripts/mock.sh 2 gemini    # no keys: mock model + local Sentry capture + span-by-span check
./scripts/smoke.sh gemini     # 1 session per variant, real Gemini + real Sentry
./scripts/experiment.sh gemini 10
```

Direct commands:

```bash
.venv/bin/python -m cache_breaker.experiment --provider gemini --model gemini-3.5-flash-lite --sessions 10 --sentry real --pace-s 5 --label full
.venv/bin/python -m cache_breaker.report results/real/<run_id>              # report.md + 4 charts
.venv/bin/python -m cache_breaker.verify_sentry_run results/real/<run_id>   # real runs: compare spans stored in Sentry with calls.csv
.venv/bin/python -m cache_breaker.verify_spans results/mock/<run_id>        # mock runs: check locally captured spans
.venv/bin/python scripts/make_terminal_demo.py results/real/<run_id> <out>  # .cast / .gif / .mp4 replay of a logged run
```

## Reliability on the free tier

- Hard per-request timeout (`CB_GEMINI_TIMEOUT_MS`, default 120 s); the SDK's own retries are disabled so every retry is visible.
- Pacing: at most one request start every `--pace-s` seconds (default 5 s = 12/min; the free tier allows 15/min for this model).
- Retries: at most 5 per call, back-off capped at 60 s, each logged to stdout (`[429]` / `[transient]`) and stored per call
  (`retries_429`, `retries_transient`, `retry_wait_s` in calls.csv). A daily-quota 429 stops the run instead of sleeping.
- A failed session is kept (status `failed`, error, trace ID), re-run once after 60 s, and listed in the report.
- Per-call latency is the successful attempt only; pacing and retry waits are reported separately.

## Outputs (`results/<real|mock>/<run_id>/`)

| File | Contents |
|---|---|
| `calls.csv` | one row per model call: input / cached / output / reasoning tokens, latency, retries, cost, response ID, trace ID |
| `turns.csv`, `sessions.csv` | per turn / per session totals, status, Sentry trace ID and conversation ID |
| `results.json`, `run_meta.json` | everything above plus model, SDK versions, price source, retry events |
| `report.md`, `summary.json`, `charts/*.png` | baseline-vs-fixed table, per-turn cache ratio, all sessions, charts |
| `sentry_check.md/json` | real runs: span-by-span comparison with what Sentry stored, including Sentry's `gen_ai.cost` |
| `run.log` | stdout of the run |

## Cost model

`cache_breaker/pricing.py` holds paid Standard-tier prices (USD per 1M tokens) with source URLs and fetch date
(https://ai.google.dev/gemini-api/docs/pricing, fetched 2026-12-16): gemini-3.5-flash-lite input 0.30, cached input 0.03,
output 2.50. cost = (input − cached) × input price + cached × cached price + output × output price. The experiments ran on
the free tier, so these are equivalent costs, not money spent. Sentry's own `gen_ai.cost.total_tokens` matched this
calculation to the 6th decimal on every call.

## Mock mode

`--mock` swaps in a fake model that follows the scripted tool plan and simulates prefix caching. Mock runs write to
`results/mock/`, use Sentry environments `mock-baseline`/`mock-fixed`, report model `mock/<model>`, and are
watermarked **MOCK DATA**. Mock numbers are not results.

## Layout

```
cache_breaker/
  gemini_agent.py     # Gemini tool loop + the two variants (system_instruction / user_text)
  agent.py            # OpenAI Agents SDK variant (optional provider)
  handbook.py         # static system prompt
  tools.py, data.py   # 4 tools + deterministic fake data
  conversation.py     # scripted 8 turns
  instrumentation.py  # sentry_sdk.init (real / local capture / off)
  experiment.py       # runner -> CSV/JSON
  report.py           # report.md + charts
  verify_sentry_run.py# real runs: Sentry spans vs CSV
  verify_spans.py     # mock runs: captured spans vs CSV
  gemini_mock.py, mock_model.py  # MOCK models
  pricing.py          # prices with source URL and fetch date
scripts/              # mock.sh, smoke.sh, experiment.sh, make_terminal_demo.py, build_submission.py, verify_sentry.py
results/real/         # real runs (committed as evidence)
```
