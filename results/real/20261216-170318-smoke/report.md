# Cache Breaker results: baseline vs fixed

- Run: `20261216-170318-smoke` (REAL (Google Gemini API)), 2026-12-16T16:03:18+00:00 to 2026-12-16T16:05:09+00:00 (UTC)
- Model: `gemini-3.5-flash-lite`, temperature 0.2, thinking_level low; target 1 sessions x 8 turns per variant, variants alternated B, F, B, F
- Sessions used for the metrics below (complete baseline/fixed pairs only): baseline n=1, fixed n=1. Sessions attempted: 2 (failed: 0; completed but unpaired, excluded: 0)
- Static handbook: 4295 tokens (o200k_base)
- Sentry: mode real, environments {'baseline': 'baseline', 'fixed': 'fixed'}, release `cache-breaker@0.1.0`
- Prices: https://ai.google.dev/gemini-api/docs/pricing (fetched 2026-12-16); cost = equivalent paid Standard-tier cost (the run itself used the free tier)
- SDKs: {'sentry-sdk': '3.1.0', 'openai-agents': '0.27.0', 'openai': '3.71.0', 'google-genai': '3.10.0'}

| Metric | Baseline | Fixed | Delta |
|---|---:|---:|---:|
| Sessions (completed) | 1 | 1 |  |
| Model calls | 15 | 15 | +0.0% |
| Input tokens | 115,136 | 118,772 | +3.2% |
| Cached input tokens (cache_read) | 4,030 | 70,500 | +1649.4% |
| Uncached input tokens | 111,106 | 48,272 | -56.6% |
| Output tokens (incl. thinking) | 4,901 | 4,523 | -7.7% |
| Cache hit ratio (cached / input) | 3.5% | 59.4% | +55.9 pp |
| Cache hit ratio, turns 2-8 | 4.1% | 63.3% | +59.2 pp |
| Model calls with any cache hit | 1 | 14 | +1300.0% |
| Cost, total (USD) | 0.04571 | 0.02790 | -38.9% |
| Cost per session, mean (USD) | 0.04571 | 0.02790 | -38.9% |
| Cost per session, std dev (USD) | 0.00000 | 0.00000 | n/a |
| Per-call latency, p50 (ms) | 3,969 | 1,211 | -69.5% |
| Per-call latency, p95 (ms) | 10,724 | 2,099 | -80.4% |
| Per-call latency, mean (ms) | 4,531 | 1,258 | -72.2% |
| Session wall time incl. pacing + retry waits, mean (s) | 70.6 | 39.5 | -44.1% |
| Tool calls | 7 | 7 | +0.0% |
| Tool errors | 1 | 1 | +0.0% |

## Retries (recorded separately; never included in latency)

| Variant | 429 retries | 5xx/transient retries | transient back-off wait (s) |
|---|---:|---:|---:|
| baseline | 0 | 1 | 2.1 |
| fixed | 1 | 0 | 0.0 |

## Cache hit ratio per turn (completed sessions)

| Turn | baseline | fixed |
|---|---:|---:|
| 1 | 0.0% | 35.9% |
| 2 | 0.0% | 60.5% |
| 3 | 13.7% | 53.6% |
| 4 | 0.0% | 71.6% |
| 5 | 0.0% | 68.6% |
| 6 | 0.0% | 65.6% |
| 7 | 0.0% | 60.3% |
| 8 | 0.0% | 75.6% |

## All sessions (including failed attempts)

| Order | Variant | Session | Attempt | Status | Conversation ID | Trace ID | Calls | Input | Cached | Cached % | Cost (USD) |
|---:|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|
| 1 | baseline | 0 | 1 | ok | `cb-baseline-00-0de29b74` | `f6594fa8041c4565afaaf0a39a2a7cf1` | 15 | 115,136 | 4,030 | 3.5% | 0.04571 |
| 2 | fixed | 0 | 1 | ok | `cb-fixed-00-6e7d741c` | `82202f6fe8bf47ee8a1ec5900077807e` | 15 | 118,772 | 70,500 | 59.4% | 0.02790 |

## Charts

![Cache hit ratio per turn](charts/cached_ratio_per_turn.png)

![Cost per session](charts/cost_per_session.png)

![Input vs cached tokens per call](charts/tokens_per_call.png)

![Per-call latency](charts/latency_per_call.png)
