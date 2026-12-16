# Cache Breaker results: baseline vs fixed

- Run: `20261216-181019-combined` (REAL (Google Gemini API)), 2026-12-16T16:10:59+00:00 to 2026-12-16T17:10:06+00:00 (UTC)
- Model: `gemini-3.5-flash-lite`, temperature 0.2, thinking_level low; target 12 sessions x 8 turns per variant, variants alternated B, F, B, F
- Sessions used for the metrics below (complete baseline/fixed pairs only): baseline n=9, fixed n=9. Sessions attempted: 28 (failed: 8; completed but unpaired, excluded: 2)
- Static handbook: 4295 tokens (o200k_base)
- Sentry: mode real, environments {'baseline': 'baseline', 'fixed': 'fixed'}, release `cache-breaker@0.1.0`
- Prices: https://ai.google.dev/gemini-api/docs/pricing (fetched 2026-12-16); cost = equivalent paid Standard-tier cost (the run itself used the free tier)
- SDKs: {'sentry-sdk': '3.1.0', 'openai-agents': '0.27.0', 'openai': '3.71.0', 'google-genai': '3.10.0'}
- Pacing: at least 5.0 s between request starts (max 12 RPM; free-tier limit 15 RPM)
- **Run stopped early: 20261216-180323-supplement: daily quota exhausted**

| Metric | Baseline | Fixed | Delta |
|---|---:|---:|---:|
| Sessions (completed) | 9 | 9 |  |
| Model calls | 135 | 135 | +0.0% |
| Input tokens | 997,466 | 1,033,769 | +3.6% |
| Cached input tokens (cache_read) | 6,008 | 565,722 | +9316.1% |
| Uncached input tokens | 991,458 | 468,047 | -52.8% |
| Output tokens (incl. thinking) | 33,426 | 33,284 | -0.4% |
| Cache hit ratio (cached / input) | 0.6% | 54.7% | +54.1 pp |
| Cache hit ratio, turns 2-8 | 0.7% | 58.6% | +57.9 pp |
| Model calls with any cache hit | 1 | 116 | +11500.0% |
| Cost, total (USD) | 0.38118 | 0.24060 | -36.9% |
| Cost per session, mean (USD) | 0.04235 | 0.02673 | -36.9% |
| Cost per session, std dev (USD) | 0.00307 | 0.00190 | -38.3% |
| Per-call latency, p50 (ms) | 2,196 | 2,864 | +30.4% |
| Per-call latency, p95 (ms) | 10,553 | 9,854 | -6.6% |
| Per-call latency, mean (ms) | 3,746 | 3,683 | -1.7% |
| Session wall time incl. pacing + retry waits, mean (s) | 120.0 | 112.5 | -6.2% |
| Tool calls | 63 | 63 | +0.0% |
| Tool errors | 9 | 9 | +0.0% |

## Retries (recorded separately; never included in latency)

| Variant | 429 retries | 5xx/transient retries | transient back-off wait (s) |
|---|---:|---:|---:|
| baseline | 0 | 34 | 235.6 |
| fixed | 1 | 58 | 532.1 |

Requests sent (including retries): 437. 429 back-off wait total: 0 s. Pacing wait total: 795 s.

## Cache hit ratio per turn (completed sessions)

| Turn | baseline | fixed |
|---|---:|---:|
| 1 | 0.0% | 32.0% |
| 2 | 0.0% | 61.8% |
| 3 | 0.0% | 50.8% |
| 4 | 0.0% | 63.6% |
| 5 | 0.0% | 67.4% |
| 6 | 0.0% | 56.7% |
| 7 | 7.4% | 55.9% |
| 8 | 0.0% | 66.5% |

## All sessions (including failed attempts)

| Order | Variant | Session | Attempt | Status | Conversation ID | Trace ID | Calls | Input | Cached | Cached % | Cost (USD) |
|---:|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|
| 1 | baseline | 0 | 1 | ok | `cb-baseline-00-be0668b1` | `d5f6fd99f2914d259abde86eb5a687a3` | 15 | 106,428 | 0 | 0.0% | 0.03972 |
| 2 | fixed | 0 | 1 | ok | `cb-fixed-00-71b6abdc` | `c29fdaf2dd2d42efa83d22039e446450` | 15 | 114,301 | 66,424 | 58.1% | 0.02504 |
| 3 | baseline | 1 | 1 | ok | `cb-baseline-01-b9f69094` | `8b3c79653b2e4712972dcdcb325ce389` | 15 | 115,025 | 0 | 0.0% | 0.04489 |
| 4 | fixed | 1 | 1 | ok | `cb-fixed-01-6625b515` | `141566e0e08340548561e5e71c825ad8` | 15 | 115,043 | 68,451 | 59.5% | 0.02519 |
| 5 | baseline | 2 | 1 | ok | `cb-baseline-02-595f8c83` | `4908e20dde87409f8df5c02de130d245` | 15 | 112,751 | 0 | 0.0% | 0.04384 |
| 6 | fixed | 2 | 1 | ok | `cb-fixed-02-906074b2` | `cbffde519fb74af780becdfc1b041ec2` | 15 | 113,888 | 68,483 | 60.1% | 0.02469 |
| 7 | baseline | 3 | 1 | ok | `cb-baseline-03-a1bf3bb5` | `467a7856cae5487f8e034ba84a23b63a` | 15 | 108,957 | 0 | 0.0% | 0.04159 |
| 8 | fixed | 3 | 1 | **failed** (turn 2: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-fixed-03-da01e231` | `4fe9cac77014403b8fceba2aef2746e7` | 3 | 16,659 | 4,052 | 24.3% | 0.00579 |
| 9 | fixed | 3 | 2 | **failed** (turn 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-fixed-03-e1069f36` | `adb1017a8a884b8abff59cbc886fbeb1` | 0 | 0 | 0 | 0.0% | 0.00000 |
| 10 | baseline | 4 | 1 | **failed** (turn 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-baseline-04-8924d861` | `925eac46649a426fbaea187e6c2a9240` | 1 | 5,132 | 0 | 0.0% | 0.00168 |
| 11 | baseline | 4 | 2 | **failed** (turn 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-baseline-04-ca722241` | `736a2cdfceba4a40a0f2e443241c0f67` | 0 | 0 | 0 | 0.0% | 0.00000 |
| 12 | fixed | 4 | 1 | **failed** (turn 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-fixed-04-7782e956` | `52697cfcdecf469faa1fb3a8f8466abc` | 0 | 0 | 0 | 0.0% | 0.00000 |
| 13 | fixed | 4 | 2 | **failed** (turn 6: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-fixed-04-375f0e2c` | `ff00a5ca08db4a648ada335f698858cc` | 12 | 89,882 | 52,438 | 58.3% | 0.02011 |
| 14 | baseline | 5 | 1 | ok | `cb-baseline-05-4af6cdf3` | `c4d057cb9c4c46098e74299c793b739b` | 15 | 119,527 | 0 | 0.0% | 0.04862 |
| 15 | fixed | 5 | 1 | **failed** (turn 4: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'messa) | `cb-fixed-05-c4feb241` | `e663761f387548d5989f98404e46cf3e` | 8 | 54,128 | 28,283 | 52.2% | 0.01506 |
| 16 | fixed | 5 | 2 | ok | `cb-fixed-05-bef0c314` | `a75f37894a2b4f408796700f3ea33e80` | 15 | 116,131 | 60,415 | 52.0% | 0.02837 |
| 17 | baseline | 6 | 1 | ok | `cb-baseline-06-3854f97b` | `5d3e573625e74045a7729a8ba41909fe` | 15 | 107,548 | 0 | 0.0% | 0.04043 |
| 18 | fixed | 6 | 1 | ok | `cb-fixed-06-bc76b190` | `a73a76ed5a7043659222f3188cdf716b` | 15 | 118,362 | 58,392 | 49.3% | 0.02998 |
| 19 | baseline | 7 | 1 | ok | `cb-baseline-07-9cb153d6` | `444925e5e79f48f8b0726937829d2a9f` | 15 | 108,720 | 0 | 0.0% | 0.04094 |
| 20 | fixed | 7 | 1 | ok | `cb-fixed-07-b09a6ce7` | `c7c805cdbe6e45c2913dd1c353c3c132` | 15 | 113,041 | 54,373 | 48.1% | 0.02793 |
| 21 | baseline | 8 | 1 | ok | `cb-baseline-08-0df3c430` | `09dd90a1fcb14a9bb14bfd495ad52d88` | 15 | 107,800 | 6,008 | 5.6% | 0.03850 |
| 22 | fixed | 8 | 1 | ok | `cb-fixed-08-be2aa83d` | `d203c2c099464f59bb70baf02211b03e` | 15 | 116,203 | 64,444 | 55.5% | 0.02706 |
| 23 | baseline | 9 | 1 | ok | `cb-baseline-09-8518986d` | `5a467a3cf31b4933955c5c510d458b6e` | 15 | 109,443 | 0 | 0.0% | 0.04214 |
| 24 | fixed | 9 | 1 | ok | `cb-fixed-09-51c7688a` | `44bfbe15d01c4cc897d45ac2bd6ddc01` | 15 | 113,875 | 68,438 | 60.1% | 0.02476 |
| 25 | baseline | 10 | 1 | ok | `cb-baseline-00-1dad0c10` | `04ba4bd6f2fc444bb596b459dd89867a` | 15 | 110,224 | 0 | 0.0% | 0.04211 |
| 26 | fixed | 10 | 1 | ok | `cb-fixed-00-51c408c1` | `62c8a841d374466bb41184a6b560bb92` | 15 | 112,925 | 56,302 | 49.9% | 0.02758 |
| 27 | baseline | 11 | 1 | ok | `cb-baseline-01-621e0caf` | `1e86981a3d3546a48556bfafe72a497b` | 15 | 109,528 | 6,015 | 5.5% | 0.04061 |
| 28 | fixed | 11 | 1 | **failed** (turn 7: DailyQuotaExhausted: 2) | `cb-fixed-01-0f6fbb97` | `2dd4302252a04d6bbb53c66fce2f80f1` | 13 | 87,053 | 44,255 | 50.8% | 0.01829 |

## Charts

![Cache hit ratio per turn](charts/cached_ratio_per_turn.png)

![Cost per session](charts/cost_per_session.png)

![Input vs cached tokens per call](charts/tokens_per_call.png)

![Per-call latency](charts/latency_per_call.png)
