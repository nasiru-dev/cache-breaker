# Sentry span check (spans dataset, queried via the Sentry API)

2/2 sessions passed all checks.

| Variant | Status | Trace | invoke_agent | chat ok / calls | chat error spans / retries | tools | tool errors | token match | Sentry gen_ai.cost (USD) | our cost (USD) | OK |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | ok | f6594fa8041c4565afaaf0a39a2a7cf1 | 8 | 15/15 | 1/1 | 7/7 | 1/1 | 15/15 | 0.045705 | 0.045705 | yes |
| fixed | ok | 82202f6fe8bf47ee8a1ec5900077807e | 8 | 15/15 | 1/1 | 7/7 | 1/1 | 15/15 | 0.027904 | 0.027904 | yes |
