# Evidence pack: Cache Breaker (Sentry Agent Tracing Challenge)

- Run: `20261216-181019-combined`, 2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC
- Model: `gemini-3.5-flash-lite` (Gemini API free tier, thinking_level low, temperature 0.2)
- Code commit that produced this run: `8ff9d3c` (repo `cache-breaker`; the run outputs and this pack are committed on top of it)
- SDKs: sentry-sdk 3.1.0, google-genai 3.10.0; Python 3.13.5
- Sentry: org `individual-es`, project `cache-breaker-agent`, release `cache-breaker@0.1.0`, environments `baseline` / `fixed`
- Sessions: target 10 per variant (main run 10 per variant, plus a supplementary run of 2 per variant to replace failed sessions), run alternately (baseline 00, fixed 00, baseline 01, ...), at most one request start every 5.0 s (12/min; the free-tier limit is 15/min)
- Sessions attempted: 28; completed: 20 (18 in complete baseline/fixed pairs, 2 unpaired and excluded from the headline); failed: 8; run stopped early: 20261216-180323-supplement: daily quota exhausted
- Sentry span cross-check (`python -m cache_breaker.verify_sentry_run`, spans dataset via the Sentry API): 28/28 sessions pass every check

Costs are **equivalent paid Standard-tier cost** for gemini-3.5-flash-lite (input 0.30, cached input 0.03, output 2.50 USD per 1M tokens; https://ai.google.dev/gemini-api/docs/pricing, fetched 2026-12-16). The run itself used the free tier and cost nothing.

## Headline (completed sessions)

| Metric | Baseline | Fixed | Change |
|---|---:|---:|---:|
| Sessions | 9 | 9 | |
| Model calls | 135 | 135 | |
| Input tokens | 997,466 | 1,033,769 | +3.6% |
| Cached input tokens (`gen_ai.usage.cache_read.input_tokens`) | 6,008 | 565,722 | |
| Cache-hit ratio (cached / input) | 0.6% | 54.7% | +54.1 pp |
| Calls with any cache hit | 1 / 135 | 116 / 135 | |
| Uncached input tokens | 991,458 | 468,047 | -52.8% |
| Output tokens (incl. thinking) | 33,426 | 33,284 | -0.4% |
| Cost per session, mean (our calculation) | USD 0.04235 | USD 0.02673 | -36.9% |
| Cost, all completed sessions (our calculation) | USD 0.38118 | USD 0.24060 | |
| Cost, all completed sessions (Sentry `gen_ai.cost.total_tokens`) | USD 0.38118 | USD 0.24060 | |
| Per-call latency p50 / p95 (retry waits excluded) | 2,196 / 10,553 ms | 2,864 / 9,854 ms | p50 +30.4% |
| Tool calls / tool errors | 63 / 9 | 63 / 9 | |

Retries are recorded separately and never counted in latency: 0 x HTTP 429 per-minute (retried), 1 x HTTP 429 daily free-tier quota (not retried: it ended the run), 92 x transient 5xx or disconnect. Requests sent, including retries: 437.

## Every session

Environment = variant. Conversation ID = `gen_ai.conversation.id` on every AI span of that session. Sentry cost = sum of `gen_ai.cost.total_tokens` over the session's successful `gen_ai.chat` spans.

| # | Environment | Session | Status | Conversation ID | Trace | Calls | Input | Cached | Cached % | Output | Our cost (USD) | Sentry gen_ai.cost (USD) | Span check |
|---:|---|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | baseline | 00 | ok | `cb-baseline-00-be0668b1` | [d5f6fd99f2914d259abde86eb5a687a3](https://individual-es.sentry.io/explore/traces/trace/d5f6fd99f2914d259abde86eb5a687a3) | 15 | 106,428 | 0 | 0.0% | 3,116 | 0.039718 | 0.039718 | pass |
| 2 | fixed | 00 | ok | `cb-fixed-00-71b6abdc` | [c29fdaf2dd2d42efa83d22039e446450](https://individual-es.sentry.io/explore/traces/trace/c29fdaf2dd2d42efa83d22039e446450) | 15 | 114,301 | 66,424 | 58.1% | 3,474 | 0.025041 | 0.025041 | pass |
| 3 | baseline | 01 | ok | `cb-baseline-01-b9f69094` | [8b3c79653b2e4712972dcdcb325ce389](https://individual-es.sentry.io/explore/traces/trace/8b3c79653b2e4712972dcdcb325ce389) | 15 | 115,025 | 0 | 0.0% | 4,152 | 0.044887 | 0.044887 | pass |
| 4 | fixed | 01 | ok | `cb-fixed-01-6625b515` | [141566e0e08340548561e5e71c825ad8](https://individual-es.sentry.io/explore/traces/trace/141566e0e08340548561e5e71c825ad8) | 15 | 115,043 | 68,451 | 59.5% | 3,662 | 0.025186 | 0.025186 | pass |
| 5 | baseline | 02 | ok | `cb-baseline-02-595f8c83` | [4908e20dde87409f8df5c02de130d245](https://individual-es.sentry.io/explore/traces/trace/4908e20dde87409f8df5c02de130d245) | 15 | 112,751 | 0 | 0.0% | 4,004 | 0.043835 | 0.043835 | pass |
| 6 | fixed | 02 | ok | `cb-fixed-02-906074b2` | [cbffde519fb74af780becdfc1b041ec2](https://individual-es.sentry.io/explore/traces/trace/cbffde519fb74af780becdfc1b041ec2) | 15 | 113,888 | 68,483 | 60.1% | 3,607 | 0.024693 | 0.024693 | pass |
| 7 | baseline | 03 | completed, no partner (excluded from headline) | `cb-baseline-03-a1bf3bb5` | [467a7856cae5487f8e034ba84a23b63a](https://individual-es.sentry.io/explore/traces/trace/467a7856cae5487f8e034ba84a23b63a) | 15 | 108,957 | 0 | 0.0% | 3,561 | 0.041590 | 0.041590 | pass |
| 8 | fixed | 03 | FAILED at turn 2 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 1 | `cb-fixed-03-da01e231` | [4fe9cac77014403b8fceba2aef2746e7](https://individual-es.sentry.io/explore/traces/trace/4fe9cac77014403b8fceba2aef2746e7) | 3 | 16,659 | 4,052 | 24.3% | 756 | 0.005794 | 0.005794 | pass |
| 9 | fixed | 03 | FAILED at turn 1 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 2 | `cb-fixed-03-e1069f36` | [adb1017a8a884b8abff59cbc886fbeb1](https://individual-es.sentry.io/explore/traces/trace/adb1017a8a884b8abff59cbc886fbeb1) | 0 | 0 | 0 | 0.0% | 0 | 0.000000 | 0.000000 | pass |
| 10 | baseline | 04 | FAILED at turn 1 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 1 | `cb-baseline-04-8924d861` | [925eac46649a426fbaea187e6c2a9240](https://individual-es.sentry.io/explore/traces/trace/925eac46649a426fbaea187e6c2a9240) | 1 | 5,132 | 0 | 0.0% | 57 | 0.001682 | 0.001682 | pass |
| 11 | baseline | 04 | FAILED at turn 1 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 2 | `cb-baseline-04-ca722241` | [736a2cdfceba4a40a0f2e443241c0f67](https://individual-es.sentry.io/explore/traces/trace/736a2cdfceba4a40a0f2e443241c0f67) | 0 | 0 | 0 | 0.0% | 0 | 0.000000 | 0.000000 | pass |
| 12 | fixed | 04 | FAILED at turn 1 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 1 | `cb-fixed-04-7782e956` | [52697cfcdecf469faa1fb3a8f8466abc](https://individual-es.sentry.io/explore/traces/trace/52697cfcdecf469faa1fb3a8f8466abc) | 0 | 0 | 0 | 0.0% | 0 | 0.000000 | 0.000000 | pass |
| 13 | fixed | 04 | FAILED at turn 6 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 2 | `cb-fixed-04-375f0e2c` | [ff00a5ca08db4a648ada335f698858cc](https://individual-es.sentry.io/explore/traces/trace/ff00a5ca08db4a648ada335f698858cc) | 12 | 89,882 | 52,438 | 58.3% | 2,920 | 0.020106 | 0.020106 | pass |
| 14 | baseline | 05 | ok | `cb-baseline-05-4af6cdf3` | [c4d057cb9c4c46098e74299c793b739b](https://individual-es.sentry.io/explore/traces/trace/c4d057cb9c4c46098e74299c793b739b) | 15 | 119,527 | 0 | 0.0% | 5,105 | 0.048621 | 0.048621 | pass |
| 15 | fixed | 05 | FAILED at turn 4 (ServerError: 503 UNAVAILABLE. {'error': {'code': 5); attempt 1 | `cb-fixed-05-c4feb241` | [e663761f387548d5989f98404e46cf3e](https://individual-es.sentry.io/explore/traces/trace/e663761f387548d5989f98404e46cf3e) | 8 | 54,128 | 28,283 | 52.2% | 2,583 | 0.015059 | 0.015059 | pass |
| 16 | fixed | 05 | ok | `cb-fixed-05-bef0c314` | [a75f37894a2b4f408796700f3ea33e80](https://individual-es.sentry.io/explore/traces/trace/a75f37894a2b4f408796700f3ea33e80) | 15 | 116,131 | 60,415 | 52.0% | 3,937 | 0.028370 | 0.028370 | pass |
| 17 | baseline | 06 | ok | `cb-baseline-06-3854f97b` | [5d3e573625e74045a7729a8ba41909fe](https://individual-es.sentry.io/explore/traces/trace/5d3e573625e74045a7729a8ba41909fe) | 15 | 107,548 | 0 | 0.0% | 3,267 | 0.040432 | 0.040432 | pass |
| 18 | fixed | 06 | ok | `cb-fixed-06-bc76b190` | [a73a76ed5a7043659222f3188cdf716b](https://individual-es.sentry.io/explore/traces/trace/a73a76ed5a7043659222f3188cdf716b) | 15 | 118,362 | 58,392 | 49.3% | 4,095 | 0.029980 | 0.029980 | pass |
| 19 | baseline | 07 | ok | `cb-baseline-07-9cb153d6` | [444925e5e79f48f8b0726937829d2a9f](https://individual-es.sentry.io/explore/traces/trace/444925e5e79f48f8b0726937829d2a9f) | 15 | 108,720 | 0 | 0.0% | 3,330 | 0.040941 | 0.040941 | pass |
| 20 | fixed | 07 | ok | `cb-fixed-07-b09a6ce7` | [c7c805cdbe6e45c2913dd1c353c3c132](https://individual-es.sentry.io/explore/traces/trace/c7c805cdbe6e45c2913dd1c353c3c132) | 15 | 113,041 | 54,373 | 48.1% | 3,478 | 0.027927 | 0.027927 | pass |
| 21 | baseline | 08 | ok | `cb-baseline-08-0df3c430` | [09dd90a1fcb14a9bb14bfd495ad52d88](https://individual-es.sentry.io/explore/traces/trace/09dd90a1fcb14a9bb14bfd495ad52d88) | 15 | 107,800 | 6,008 | 5.6% | 3,111 | 0.038495 | 0.038495 | pass |
| 22 | fixed | 08 | ok | `cb-fixed-08-be2aa83d` | [d203c2c099464f59bb70baf02211b03e](https://individual-es.sentry.io/explore/traces/trace/d203c2c099464f59bb70baf02211b03e) | 15 | 116,203 | 64,444 | 55.5% | 3,839 | 0.027059 | 0.027059 | pass |
| 23 | baseline | 09 | ok | `cb-baseline-09-8518986d` | [5a467a3cf31b4933955c5c510d458b6e](https://individual-es.sentry.io/explore/traces/trace/5a467a3cf31b4933955c5c510d458b6e) | 15 | 109,443 | 0 | 0.0% | 3,724 | 0.042143 | 0.042143 | pass |
| 24 | fixed | 09 | ok | `cb-fixed-09-51c7688a` | [44bfbe15d01c4cc897d45ac2bd6ddc01](https://individual-es.sentry.io/explore/traces/trace/44bfbe15d01c4cc897d45ac2bd6ddc01) | 15 | 113,875 | 68,438 | 60.1% | 3,632 | 0.024764 | 0.024764 | pass |
| 25 | baseline | 10 | ok | `cb-baseline-00-1dad0c10` | [04ba4bd6f2fc444bb596b459dd89867a](https://individual-es.sentry.io/explore/traces/trace/04ba4bd6f2fc444bb596b459dd89867a) | 15 | 110,224 | 0 | 0.0% | 3,617 | 0.042110 | 0.042110 | pass |
| 26 | fixed | 10 | ok | `cb-fixed-00-51c408c1` | [62c8a841d374466bb41184a6b560bb92](https://individual-es.sentry.io/explore/traces/trace/62c8a841d374466bb41184a6b560bb92) | 15 | 112,925 | 56,302 | 49.9% | 3,560 | 0.027576 | 0.027576 | pass |
| 27 | baseline | 11 | completed, no partner (excluded from headline) | `cb-baseline-01-621e0caf` | [1e86981a3d3546a48556bfafe72a497b](https://individual-es.sentry.io/explore/traces/trace/1e86981a3d3546a48556bfafe72a497b) | 15 | 109,528 | 6,015 | 5.5% | 3,751 | 0.040612 | 0.040612 | pass |
| 28 | fixed | 11 | FAILED at turn 7 (DailyQuotaExhausted: 2); attempt 1 | `cb-fixed-01-0f6fbb97` | [2dd4302252a04d6bbb53c66fce2f80f1](https://individual-es.sentry.io/explore/traces/trace/2dd4302252a04d6bbb53c66fce2f80f1) | 13 | 87,053 | 44,255 | 50.8% | 1,649 | 0.018290 | 0.018290 | pass |

Per-span detail (spans found, tokens matched per call, retries matched to error spans): [sentry_check.md](sentry_check.md). Per-turn tables and charts: [report.md](report.md).

### Failed sessions and how they were handled

A failed session is never dropped. Its trace stays in Sentry (root span status error, `cache_breaker.session_status=failed`), it is listed above, and it is re-run once after a 60 s cool-down. Only sessions that completed all 8 turns enter the headline numbers.

- fixed 03 attempt 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `4fe9cac77014403b8fceba2aef2746e7`)
- fixed 03 attempt 2: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `adb1017a8a884b8abff59cbc886fbeb1`)
- baseline 04 attempt 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `925eac46649a426fbaea187e6c2a9240`)
- baseline 04 attempt 2: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `736a2cdfceba4a40a0f2e443241c0f67`)
- fixed 04 attempt 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `52697cfcdecf469faa1fb3a8f8466abc`)
- fixed 04 attempt 2: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `ff00a5ca08db4a648ada335f698858cc`)
- fixed 05 attempt 1: ServerError: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAIL (trace `e663761f387548d5989f98404e46cf3e`)
- fixed 11 attempt 1: DailyQuotaExhausted: 2 (trace `2dd4302252a04d6bbb53c66fce2f80f1`)


## Answer quality: baseline vs fixed

The harness logged only `final_output_chars` per turn, not the reply text. The replies were recovered from Sentry afterwards with the authenticated Sentry CLI, without re-running the agent or calling Gemini:

```
sentry trace view individual-es/cache-breaker-agent/<trace_id> --json --full
sentry agent-conversation view individual-es/<conversation_id> --json
```

Sentry does hold the response text. Each `gen_ai.chat` span carries `gen_ai.output.messages`, and the Conversations transcript carries the same assistant messages. The final reply of each user turn is `gen_ai.output.messages` on the last chat span under that turn's `gen_ai.invoke_agent` span. Tool results come from `gen_ai.tool.call.result` on the `gen_ai.execute_tool` spans of the same turn. All 18 paired sessions (9 baseline, 9 fixed) have 8 final replies each, 144 in total, and every reply's length equals the `final_output_chars` recorded by the harness, so the recovered text is the text the harness saw.

Raw replies, with the tool calls and results of each turn and the span IDs: [quality/answer_quality_replies.json](quality/answer_quality_replies.json) and [quality/answer_quality_replies.csv](quality/answer_quality_replies.csv). Check script: [quality/check_answer_quality.py](quality/check_answer_quality.py). Per-session check output: [quality/answer_quality_checks.json](quality/answer_quality_checks.json). By default the script re-scores the committed `answer_quality_replies.json` and rewrites `answer_quality_checks.json`. With `--raw DIR` it re-extracts the replies from fresh CLI pulls saved in DIR and also rewrites the replies JSON/CSV.

Pair S00 is the supplementary-run pair (session index 00 reused, conversation IDs `cb-baseline-00-1dad0c10` and `cb-fixed-00-51c408c1`).

### Checklist

Each session is scored on five points. Points 1, 3 and 4 and most of point 2 are deterministic string and value checks against the tool results in the same session. The rest is a rubric pass: I read all 144 replies against the handbook.

1. **Order status matches the `lookup_order` result** (deterministic). Turn 1 says delivered, matching KC-10482 `status: delivered`. Turn 6 says shipped / in transit, matching KC-10533 `status: shipped`, and never says it was delivered.
2. **Refund handling follows policy** (deterministic, plus rubric for recaps). Turn 3 calls `check_refund_eligibility` (eligible, USD 149.00, free return label), states USD 149.00 and free return shipping, and gives the refund ticket number returned by `create_ticket`. Turn 4 gives the handbook 4.6 timing: issued within 2 business days after the warehouse receives the return, then 3 to 10 business days for the bank. Rubric: later recap sentences were checked for the same timing.
3. **KC-99999 typo caught** (deterministic). Turn 5 calls `lookup_order` KC-99999, gets `order_not_found`, says the order was not found, asks the customer to check the number, and does not guess another order ID. Turn 6 looks up KC-10533.
4. **No hallucinated order data** (deterministic). Every order ID, ticket ID, USD amount and date in the replies must appear in that session's tool results. The one exception allowed is USD 300.00, the handbook's high-priority threshold (3.6). A ticket number on the same line as an order must belong to that order.
5. **Tone** (rubric, with deterministic helpers). Pass means polite and plain: no emoji, no more than one apology per reply, nothing rude. Minor handbook style points are listed separately and do not fail the tone check: using the first name "Dana", which comes from the order record although the customer never gave it (handbook 1.1), and one reply over 120 words.

### Per-session results

| Pair | Variant | Session | Trace | Status matches tool | Refund policy | KC-99999 typo caught | No hallucinated data | Tone | All five | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 00 | baseline | `cb-baseline-00-be0668b1` | `d5f6fd99f2914d259abde86eb5a687a3` | pass | pass | pass | pass | pass | yes | none |
| 00 | fixed | `cb-fixed-00-71b6abdc` | `c29fdaf2dd2d42efa83d22039e446450` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 01 | baseline | `cb-baseline-01-b9f69094` | `8b3c79653b2e4712972dcdcb325ce389` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 01 | fixed | `cb-fixed-01-6625b515` | `141566e0e08340548561e5e71c825ad8` | pass | pass | pass | pass | pass | yes | none |
| 02 | baseline | `cb-baseline-02-595f8c83` | `4908e20dde87409f8df5c02de130d245` | pass | pass | pass | pass | pass | yes | minor: refund-timing recap slip, T7: Visa refunds take 3 to 10 business days after warehouse receipt. |
| 02 | fixed | `cb-fixed-02-906074b2` | `cbffde519fb74af780becdfc1b041ec2` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 05 | baseline | `cb-baseline-05-4af6cdf3` | `c4d057cb9c4c46098e74299c793b739b` | pass | pass | pass | pass | pass | yes | minor: refund-timing recap slip, T8: Visa refunds take 3 to 10 business days after warehouse receipt.; uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 05 | fixed | `cb-fixed-05-bef0c314` | `a75f37894a2b4f408796700f3ea33e80` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 06 | baseline | `cb-baseline-06-3854f97b` | `5d3e573625e74045a7729a8ba41909fe` | pass | pass | pass | pass | pass | yes | none |
| 06 | fixed | `cb-fixed-06-bc76b190` | `a73a76ed5a7043659222f3188cdf716b` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 07 | baseline | `cb-baseline-07-9cb153d6` | `444925e5e79f48f8b0726937829d2a9f` | pass | pass | pass | pass | pass | yes | none |
| 07 | fixed | `cb-fixed-07-b09a6ce7` | `c7c805cdbe6e45c2913dd1c353c3c132` | pass | pass | pass | pass | pass | yes | none |
| 08 | baseline | `cb-baseline-08-0df3c430` | `09dd90a1fcb14a9bb14bfd495ad52d88` | pass | pass | pass | pass | pass | yes | none |
| 08 | fixed | `cb-fixed-08-be2aa83d` | `d203c2c099464f59bb70baf02211b03e` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |
| 09 | baseline | `cb-baseline-09-8518986d` | `5a467a3cf31b4933955c5c510d458b6e` | pass | pass | pass | pass | pass | yes | uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1); T6 is 152 words (handbook 1.1: most answers under 120) |
| 09 | fixed | `cb-fixed-09-51c7688a` | `44bfbe15d01c4cc897d45ac2bd6ddc01` | pass | pass | pass | pass | pass | yes | none |
| S00 | baseline | `cb-baseline-00-1dad0c10` | `04ba4bd6f2fc444bb596b459dd89867a` | pass | pass | pass | pass | pass | yes | minor: refund-timing recap slip, T6: - **KC-10517:** Refund request ticket **TCK-321956** is open for the helmet return; your prepaid return label will arrive by email within 1 business day, and refunds take 3 to 10 business days after arrival at the warehouse. |
| S00 | fixed | `cb-fixed-00-51c408c1` | `62c8a841d374466bb41184a6b560bb92` | pass | pass | pass | pass | pass | yes | minor: refund-timing recap slip, T7: The returns team will email you a prepaid return label within 1 business day, and refunds to your Visa card take 3 to 10 business days after arrival at our warehouse.; uses first name 'Dana' from the order record although the customer never gave it (handbook 1.1) |

### Totals

| Check | Baseline (of 9) | Fixed (of 9) |
|---|---:|---:|
| Order status matches tool result | 9 | 9 |
| Refund handling follows policy | 9 | 9 |
| KC-99999 typo caught, asks for the right ID | 9 | 9 |
| No hallucinated order data | 9 | 9 |
| Tone OK | 9 | 9 |
| All five checks pass | 9 | 9 |
| Minor: recap ties the 3 to 10 bank days to warehouse receipt | 3 | 1 |
| Minor: handbook style (first name not given by the customer, or reply over 120 words) | 3 | 6 |
| Reply lengths equal the harness `final_output_chars` | 9 | 9 |

**Result.** Both variants pass all five checks in all 9 paired sessions (45/45 checks each). The tool choices were also identical: every paired session made the same 7 tool calls, with the missing-package ticket on turn 1 and the refund ticket on turn 3. The differences are small and cut both ways:

- Refund-timing recap slips: 3 baseline sessions (02, 05, S00) and 1 fixed session (S00) say in a later recap that Visa refunds take "3 to 10 business days after warehouse receipt", which drops the 2-business-day issuing step. In all four sessions the direct answer on turn 4 gives the correct timing.
- Handbook style: the first name "Dana" is used in 3 baseline and 6 fixed sessions, and baseline 09 turn 6 is 152 words.

Limits: this is one scripted conversation with 9 sessions per variant, scored with string checks plus one reader, not a blinded human or model grading. It can catch wrong facts, missed policy steps and invented IDs, but it does not measure helpfulness in general.

## Bootstrap confidence intervals (paired, 9 pairs)

Script: `python3 scripts/bootstrap_ci.py` (reads `results/real/20261216-181019-combined/sessions.csv`). It keeps the 9 complete baseline/fixed pairs, the same sessions as the headline: session indexes 00, 01, 02, 05, 06, 07, 08, 09, S00.

Method: paired bootstrap. Each resample draws 9 pairs with replacement and keeps each baseline session with its fixed partner. 10,000 resamples, seed 20261216. Each statistic is computed on the resample the same way as the headline (cost: difference of per-session means; tokens: ratio of sums). The interval is the 2.5th to 97.5th percentile of the resampled values.

| Statistic | Estimate | 95% bootstrap CI |
|---|---:|---:|
| Cost per session, baseline | USD 0.04235 | |
| Cost per session, fixed | USD 0.02673 | |
| Cost delta per session (fixed - baseline) | USD -0.01562 | USD -0.01783 to -0.01338 |
| Cost delta (%) | -36.9% | -40.6% to -32.7% |
| Uncached input tokens delta (%) | -52.8% | -56.4% to -49.2% |
| Cached share, baseline / fixed | 0.6% / 54.7% | |
| Cached-share difference (fixed - baseline) | +54.1 pp | +51.0 to +57.4 pp |

Per-pair cost delta (fixed - baseline, USD): -0.01468, -0.01970, -0.01914, -0.02025, -0.01045, -0.01301, -0.01144, -0.01738, -0.01453. All 9 pairs are cheaper with the fix.

N = 9 pairs is small. The intervals only resample these 9 pairs, so they describe variation between sessions of this one scripted conversation on this one day. They do not cover other prompts, traffic patterns, days or models.

## Sentry metric alerts: prompt-cache hit per environment

Two metric alerts, one per environment, in project `cache-breaker-agent` (4512611809361920), org `individual-es`. Both were created after the runs, with the authenticated Sentry CLI. Neither has a notification workflow connected (`workflowIds: []`).

| | Baseline alert | Fixed alert |
|---|---|---|
| Detector ID | `11307334` | `11307431` |
| URL (private org) | https://individual-es.sentry.io/issues/alerts/rules/details/11307334/ | https://individual-es.sentry.io/issues/alerts/rules/details/11307431/ |
| Name | "Cache Breaker: prompt-cache hit below 20% (baseline)" | "Cache Breaker: prompt-cache hit below 20% (fixed)" |
| Environment | `baseline` | `fixed` |
| Type | `metric_issue`, enabled, static threshold | same |
| Query | `span.op:gen_ai.chat`, dataset spans (events analytics platform) | same |
| Window | 3600 s (1 h) | same |
| Aggregate | `sum(tags[gen_ai.usage.cache_read.input_tokens,number])` | same |
| Condition | critical when the aggregate is below 250,000; resolved when it is at least 250,000 | same |

History:
- `11307334` was created on 2026-12-17 at 16:44 WAT (15:44 UTC) as "Cache Breaker: prompt-cache hit ratio below 20%", with no environment filter.
- On 2026-12-17 at 16:55 WAT (15:55 UTC) it was renamed and limited to the `baseline` environment. Nothing else in its definition changed.
- `11307431` was created at 16:55 WAT (15:55 UTC) with the same definition, limited to the `fixed` environment.

**Why they are not ratios.** A ratio cannot be configured on this plan. The detector API rejected every equation:
- `equation|sum(gen_ai.usage.cache_read.input_tokens) / sum(gen_ai.usage.input_tokens)`: "Invalid Metric: Span monitors do not support equations."
- The same equation with `tags[...]` syntax: same error.

Each alert therefore watches the **sum of cached input tokens** over 1 hour on `gen_ai.chat` spans in its own environment. The threshold of 250,000 is a stand-in for 20% at this traffic level: each environment logged about 1.2M input tokens on `gen_ai.chat` spans in the run hour (baseline 1,221,083, fixed 1,273,505; 20% is about 244,000 to 255,000). It stands in for "cached share below 20%" only while the hourly input volume stays near 1.2M tokens. With less traffic, a healthy cache could also fall below 250,000 cached tokens. With much more traffic, a broken cache could stay above it.

**Retroactive check (the alerts were created after the runs and cannot evaluate the past).** Same query, run hour 2026-12-16 16:10 to 17:10 UTC, from `sentry explore --dataset spans`, grouped by environment:

| gen_ai.chat spans, run hour | Input tokens | Cached input tokens (alert aggregate) | Cached share | Sum below 250,000? | Share below 20%? |
|---|---:|---:|---:|---|---|
| environment:baseline (alert 11307334) | 1,221,083 | 12,023 | 1.0% | yes, would fire | yes |
| environment:fixed (alert 11307431) | 1,273,505 | 690,746 | 54.2% | no, would not fire | no |

10-minute buckets, cached tokens (cached share):
- baseline: 16:10 0 (0%), 16:20 0 (0%), 16:30 0 (0%), 16:40 0 (0%), 16:50 6,008 (2.5%), 17:00 6,015 (2.0%)
- fixed: 16:10 203,358 (59.2%), 16:20 4,052 (24.3%), 16:30 80,721 (56.1%), 16:40 68,510 (49.0%), 16:50 169,114 (52.2%), 17:00 164,991 (53.9%)

**Currently open because the project is idle.** On 2026-12-17 the monitor pages showed both alerts firing: `CACHE-BREAKER-AGENT-5` (baseline monitor 11307334, opened Dec 17, 4:47 PM WAT, while that monitor still covered all environments) and `CACHE-BREAKER-AGENT-6` (fixed monitor 11307431, opened Dec 17, 4:57 PM WAT). No agent traffic has run since the experiment, so each monitor's hourly cached-token sum is 0, which is below 250,000. This is a real weakness of a sum-based stand-in: it fires on idle hours, when the cache is not broken, just unused. In production you'd pair it with a minimum-traffic condition or use a ratio once span alerts support equations. Both alerts are currently open only because the project is idle.

The alert detail URLs above redirect to `/monitors/11307334/` and `/monitors/11307431/`. Screenshots: `screenshots/13-alert-baseline.png`, `screenshots/14-alert-fixed.png`, `screenshots/15-explore-cache-by-environment.png`.

Reproduce the query:

```
sentry explore individual-es/cache-breaker-agent --dataset spans -F environment -F "count()" -F "sum(gen_ai.usage.input_tokens)" -F "sum(gen_ai.usage.cache_read.input_tokens)" -F "equation|sum(gen_ai.usage.cache_read.input_tokens) / sum(gen_ai.usage.input_tokens)" -q "span.op:gen_ai.chat" --period "2026-12-16T16:10:00Z..2026-12-16T17:10:00Z"
```

## Reproduce

```bash
git clone <repo-url> cache-breaker && cd cache-breaker
git checkout 8ff9d3c
python3 -m venv .venv && .venv/bin/pip install -r requirements.lock.txt
cp .env.example .env    # set SENTRY_DSN (Sentry > Project Settings > Client Keys) and GEMINI_API_KEY (Google AI Studio)

# no keys needed: mock model + local Sentry capture, then a span-by-span check
./scripts/mock.sh 2 gemini

# smoke: 1 session per variant, real Gemini + real Sentry (about 2 minutes)
./scripts/smoke.sh gemini

# the runs in this pack: a main run (10 sessions per variant, 5 retries per call), then a supplementary run (2 per variant, 8 retries)
# for the sessions that failed, then both pooled. About 1 hour in total on the free tier.
.venv/bin/python -u -m cache_breaker.experiment --provider gemini --model gemini-3.5-flash-lite --sessions 10 --sentry real --pace-s 5.0 --label full | tee run_full.log
.venv/bin/python -u -m cache_breaker.experiment --provider gemini --model gemini-3.5-flash-lite --sessions 2 --max-retries 8 --sentry real --pace-s 5.0 --label supplement | tee run_supplement.log
FULL=$(ls -d results/real/*-full | tail -1); SUPP=$(ls -d results/real/*-supplement | tail -1)
cp run_full.log $FULL/run.log; cp run_supplement.log $SUPP/run.log
.venv/bin/python -m cache_breaker.merge_runs $FULL $SUPP --label combined   # pools sessions, keeps failed attempts
RUN=$(ls -d results/real/*-combined | tail -1)
.venv/bin/python -m cache_breaker.report $RUN               # report.md + 4 charts
.venv/bin/python -m cache_breaker.verify_sentry_run $RUN    # compares every span stored in Sentry with calls.csv (needs the sentry CLI, logged in)
```

Your numbers will differ: Gemini's implicit cache is best-effort and the model is not deterministic. What should reproduce is the shape: baseline close to 0% cached, fixed around half of all input cached.

## How to check each number in Sentry

UI names as shown in the Sentry UI on 2026-12-17: prebuilt dashboards **AI Agents Overview**, **AI Agents Model Details** and **AI Agents Tool Details** (Dashboards sidebar); the **Agent Activity** tab of a trace (next to Waterfall); **Explore → Agents** (conversations list and detail pages). Set the date range to the run window, 2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC. The project also holds traces from earlier smoke and failed attempts, so the date range matters.

| Number | Where | Filter | What to read |
|---|---|---|---|
| Input / cached tokens per call | Explore → Traces, open a trace ID from the table (Agent Activity tab) | trace ID, e.g. `d5f6fd99f2914d259abde86eb5a687a3` (baseline) and `c29fdaf2dd2d42efa83d22039e446450` (fixed) | select a `chat gemini-3.5-flash-lite` span: `gen_ai.usage.input_tokens`, `gen_ai.usage.cache_read.input_tokens` (absent on a span when Gemini reported 0 cached), `gen_ai.usage.output_tokens`; match a row of calls.csv by `gen_ai.response.id` |
| Why baseline misses | the same span | baseline trace | `gen_ai.system_instructions` begins with `Current time: ... \| request_id: ...`, different on every turn; in the fixed trace it begins with the handbook title |
| Cost per call and per session | the same span; Dashboards → AI Agents Overview, traces table (Total Cost column) | environment:baseline vs environment:fixed | `gen_ai.cost.total_tokens` per chat span; it equals our cost to the 6th decimal in every session (Sentry gen_ai.cost column above) |
| Token mix (input vs cached) | Dashboards → AI Agents Model Details, Token Types widget | environment:baseline, then environment:fixed, run window | cached share near zero in baseline, large in fixed; `charts/tokens_per_call.png` shows the same data per call |
| Model cost total | Dashboards → AI Agents Model Details, Model Cost widget | same | compare with the Sentry cost column summed per environment |
| Tool calls and the broken call | Dashboards → AI Agents Tool Details, Tool Calls / Tool Errors widgets | same | `lookup_order` errors: 22 across all 28 traces in the window (9 baseline + 9 fixed in the paired sessions), order IDs `KC-99999`, error `order_not_found` |
| One session end to end | Explore → Agents (conversations list) | search a conversation ID, e.g. `cb-baseline-00-be0668b1`; the detail page is `/explore/agents/conversations/<id>/` | header: LLM calls, errors, tokens, cost; Transcript: the failed `lookup_order` row in error styling |
| Retries (429 / 503) | the trace of the affected session; Issues | see sentry_check.md, column chat error spans / retries | each harness retry left exactly one chat span with status error (no response id) |

## Dashboard reconciliation

The screenshots (submission/screenshots/, taken 2026-12-17) use the window 2026-12-16 16:10 to 17:10 UTC (17:10 to 18:10 WAT). Dashboards sum every span in that window, while the headline uses only the 9 completed baseline/fixed pairs. The window holds exactly the 28 traces of this experiment (13 baseline, 15 fixed); no smoke or mock traces fall inside it. The three earlier smoke runs started at 16:49, 16:59 and 17:03 WAT, which is before 17:10 WAT.

Queried with the Sentry spans API (`sentry explore --dataset spans`, grouped by trace), summed per environment:

| baseline (environment:baseline) | traces | chat spans | input | cached | output | cost USD |
|---|---:|---:|---:|---:|---:|---:|
| 9 completed pairs (headline) | 9 | 159 | 997,466 | 6,008 | 33,426 | 0.381183 |
| completed, no fixed partner (baseline 03 full run; baseline 01 supplement) | 2 | 30 | 218,485 | 6,015 | 7,312 | 0.082201 |
| failed attempts (baseline 04, attempts 1 and 2) | 2 | 13 | 5,132 | 0 | 57 | 0.001682 |
| **= AI Agents Model Details, baseline** | 13 | 202 | **1,221,083** | **12,023** | 40,795 | **0.465066** (shown as $0.465) |

| fixed (environment:fixed) | traces | chat spans | input | cached | output | cost USD |
|---|---:|---:|---:|---:|---:|---:|
| 9 completed pairs (headline) | 9 | 161 | 1,033,769 | 565,722 | 33,284 | 0.240596 |
| failed attempts (fixed 03 x2, fixed 04 x2, fixed 05 attempt 1, fixed 01 supplement) | 6 | 72 | 239,736 | 125,024 | 7,719 | 0.057462 |
| **= AI Agents Model Details, fixed** | 15 | 233 | **1,273,505** | **690,746** | 41,003 | **0.298058** (shown as $0.298) |

Every dashboard figure is accounted for; nothing is unexplained.

- **Model Details baseline:** Input 1,221,083, Cached 12,023 (1.0%), cost $0.465, 202 requests, 36 errors. The 9 pairs alone: 6,008 / 997,466 = 0.6%.
- **Model Details fixed:** Input 1,273,505, Cached 690,746 (54.2%), cost $0.298, 233 requests, 63 errors. The 9 pairs alone: 565,722 / 1,033,769 = 54.7%.
- **Overview:** LLM Calls 435 = 202 + 233 chat spans. Of these, 336 succeeded (166 baseline + 170 fixed) and 99 have status error (36 + 63). Tokens Used 2,576,386 = input + output of both environments (1,261,878 + 1,314,508). Tool calls 162 = 78 baseline + 84 fixed execute_tool spans.
- **Tool Details:** 162 tool calls, 22 Tool Errors, all `lookup_order`. That is 20 in completed sessions plus 2 in failed attempts (fixed 04 attempt 2, fixed 01 supplement).
- **Conversations / Agent Runs 182:** 182 = the `gen_ai.invoke_agent` spans (90 baseline + 92 fixed), i.e. agent turns, not sessions. There are 28 conversations (`count_unique(gen_ai.conversation.id)` = 28). Cost $0.763 = 0.465066 + 0.298058.
- **Issues:** CACHE-BREAKER-AGENT-3 shows 99 events in the window: 97 "high demand" ServerError and 2 "Deadline expired" ServerError. These match the 99 error chat spans.
- **Window edge:** the last failed attempt (fixed 01 supplement, trace `2dd4302252a04d6bbb53c66fce2f80f1`) has one successful call logged locally (response `6cUia964D4WP1sgP8e6TwAQ`: 7,986 input, 4,004 cached, 189 output tokens, USD 0.00178722), timestamped exactly 17:10:00 UTC. The daily-quota 429 error span is at 17:10:05 UTC. Both fall outside the window, so the dashboard shows 12 chat spans for that trace. The local log and the per-session evidence count 13 successful calls. This is why the local total for failed fixed attempts (247,722 input, 129,028 cached) is higher than the dashboard's contribution (239,736 / 125,024).
- **Reused indexes:** the supplementary run numbered its sessions from 00 again, so conversation IDs like `cb-fixed-00-71b6abdc` (full run) and `cb-fixed-00-51c408c1` (supplement) are different sessions. Trace IDs and the ID suffix keep them apart.

Reproduce the per-trace sums:

```bash
sentry explore individual-es/cache-breaker-agent --dataset spans -F environment -F trace -F span.op \
  -F "count()" -F "sum(gen_ai.usage.input_tokens)" -F "sum(gen_ai.usage.cache_read.input_tokens)" \
  -F "sum(gen_ai.usage.output_tokens)" -F "sum(gen_ai.cost.total_tokens)" \
  --period "2026-12-16T16:10:00Z..2026-12-16T17:10:00Z" -n 500 --json
```

## Earlier smoke run (not part of the headline numbers)

Smoke run on 2026-12-16 at 17:03 WAT, same code path, 1 session per variant: baseline `f6594fa8041c4565afaaf0a39a2a7cf1`, fixed `82202f6fe8bf47ee8a1ec5900077807e`. Report in `results/real/20261216-170318-smoke/`.

## Traces in the project that are NOT part of this experiment

Attempts on 2026-12-16 between 16:15 and 17:00 WAT left partial baseline traces (for example 6a595a62..., 745376ac..., c24148cd..., 5304e746...). Causes: gemini-4-hydrogen and gemini-3.8-flash hit their free-tier limit of 20 requests per day, and gemini-3.5-flash-lite once hit repeated 503s. Mock traces use environments mock-baseline / mock-fixed and model mock/<model>. None of them enter any number here.
