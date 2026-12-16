# Cache Breaker results: baseline vs fixed

- Run: `20261216-170318-smoke` (REAL (Google Gemini API))
- Model: `gemini-3.5-flash-lite`, temperature 0.2, 1 sessions x 8 turns per variant
- Static handbook: 4295 tokens (o200k_base); prompt_cache_key `kestrel-support-handbook-v7`
- Sentry: mode real, environments {'baseline': 'baseline', 'fixed': 'fixed'}, release `cache-breaker@0.1.0`
- Prices: https://ai.google.dev/gemini-api/docs/pricing (fetched 2026-12-16)
- SDKs: {'sentry-sdk': '3.1.0', 'openai-agents': '0.27.0', 'openai': '3.71.0', 'google-genai': '3.10.0'}

| Metric | Baseline | Fixed | Delta |
|---|---:|---:|---:|
| Model calls (total) | 15 | 15 | +0.0% |
| Input tokens (total) | 115,136 | 118,772 | +3.2% |
| Cached input tokens (total) | 4,030 | 70,500 | +1649.4% |
| Uncached input tokens (total) | 111,106 | 48,272 | -56.6% |
| Output tokens (total) | 4,901 | 4,523 | -7.7% |
| Cache hit ratio (all turns) | 3.5% | 59.4% | +55.9 pp |
| Cache hit ratio (turns 2-8) | 4.1% | 63.3% | +59.2 pp |
| Cost, total (USD) | 0.04571 | 0.02790 | -38.9% |
| Cost per session (USD) | 0.04571 | 0.02790 | -38.9% |
| Latency per session, mean (s) | 70.63 | 39.46 | -44.1% |
| Latency per turn, mean (ms) | 8,829 | 4,933 | -44.1% |
| Latency per turn, p50 (ms) | 6,634 | 2,288 | -65.5% |
| Tool calls (total) | 7 | 7 | +0.0% |
| Tool errors (total) | 1 | 1 | +0.0% |

## Cache hit ratio per turn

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

## Sessions and Sentry trace IDs

| Variant | Session | Conversation ID | Trace ID | Input | Cached | Cost (USD) |
|---|---:|---|---|---:|---:|---:|
| baseline | 0 | `cb-baseline-00-0de29b74` | `f6594fa8041c4565afaaf0a39a2a7cf1` | 115,136 | 4,030 | 0.04571 |
| fixed | 0 | `cb-fixed-00-6e7d741c` | `82202f6fe8bf47ee8a1ec5900077807e` | 118,772 | 70,500 | 0.02790 |

## Charts

![Cache hit ratio per turn](charts/cached_ratio_per_turn.png)

![Cost per session](charts/cost_per_session.png)

![Turn latency](charts/latency_per_turn.png)
