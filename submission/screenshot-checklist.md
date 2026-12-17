# Screenshot checklist (captured 2026-12-17)

Org `individual-es`, project `cache-breaker-agent`. Every window-based shot uses **2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC** (shown in the UI as "Dec 16, 5:10 PM-Dec 16, 6:10 PM"). All 17 shots are in `screenshots/` and were checked by eye.

UI names as shown in Sentry: prebuilt dashboards **AI Agents Overview**, **AI Agents Model Details**, **AI Agents Tool Details**; the **Agent Activity** tab of a trace (next to Waterfall); **Explore → Agents** for conversations.

Dashboard totals cover all 28 traces in the window, including failed attempts and unpaired sessions. The headline uses the 9 completed pairs only. See "Dashboard reconciliation" in evidence.md.

| # | File | Open | Filter / action | Visible in the shot | Numbers |
|---:|---|---|---|---|---|
| 1 | 01-agents-overview.png | Dashboards → AI Agents Overview | run window, all environments | LLM Calls, Tokens Used, tool-call chart, traces table (Errors, LLM Calls, Tool Calls, Total Tokens, Total Cost) | LLM Calls 435; Tokens Used 2,576,386 (window totals, all 28 traces) |
| 2 | 02-models-baseline.png | Dashboards → AI Agents Model Details | environment:baseline | Model Cost, Tokens Used, Token Types, Models table | Input 1,221,083; Cached 12,023; Output 40,795; cost $0.465; 202 requests, 36 errors. Pairs only: 997,466 / 6,008 (0.6%), USD 0.38118 |
| 3 | 03-models-fixed.png | Dashboards → AI Agents Model Details | environment:fixed | same widgets | Input 1,273,505; Cached 690,746; Output 41,003; cost $0.298; 233 requests, 63 errors. Pairs only: 1,033,769 / 565,722 (54.7%), USD 0.24060 |
| 4 | 04-baseline-trace-ai-spans.png | trace d5f6fd99f2914d259abde86eb5a687a3 | Agent Activity tab | agent-turn tree with chat and tool spans; first chat span selected, System panel starts with "Current time: ..." | 46 spans, 0 issues, env baseline |
| 5 | 05-baseline-chat-attrs.png | same trace | turn 2 first chat span a7d9be94ace6760b, Attributes filtered "tokens" | input/output/reasoning token attributes, no cache_read | input 6,181, output 242, reasoning 115, cached 0 |
| 5b | 05b-baseline-chat-system-instructions.png | same span | Input tab | system instructions start with "Current time: 2026-12-16T16:11:11+00:00 \| request_id: ..." | |
| 6 | 06-fixed-chat-attrs.png | trace c29fdaf2dd2d42efa83d22039e446450 | turn 2 first chat span 9f3c373fc755d361, Attributes filtered "tokens" | cache_read attribute present | input 6,619, cache_read 4,044, output 247 |
| 6b | 06b-fixed-chat-system-instructions.png | same span | Input tab | system instructions start with "Kestrel Cycles - Customer Support Agent Handbook (v7.3)" | |
| 7 | 07-conversations-list.png | Explore → Agents | run window, all environments | conversations list with duration, LLM calls, errors, cost, tools | 28 conversations in the window |
| 8 | 08-conversation-tool-error.png | /explore/agents/conversations/cb-baseline-00-be0668b1/ | Transcript tab, turn 5 | failed lookup_order KC-99999 in red, agent asks to double-check, customer corrects to KC-10533 | header: LLM Calls 15, Tokens 109K, Cost $0.0397, Errors 1 |
| 9 | 09-agents-tools.png | Dashboards → AI Agents Tool Details | run window | Tool Calls and Tool Errors widgets, Tools table | Tool Calls 162; Tool Errors 22 (all lookup_order) |
| 10 | 10-full-trace-http.png | trace d5f6fd99f2914d259abde86eb5a687a3 | Waterfall tab | http.client child under each chat span; red failed lookup_order | root duration 1.22 min |
| 11 | 11-issues.png | Issues | run window | CACHE-BREAKER-AGENT-3 ServerError "high demand" | 99 events (97 high demand + 2 deadline expired) |
| 12 | 12-explore-cache-read.png | Explore → Traces | span.op:gen_ai.chat, sum(gen_ai.usage.cache_read.input_tokens), group by environment | aggregates table fixed vs baseline | 690K vs 12K |
| 13 | 13-alert-baseline.png | Monitors, Metric, 11307334 (alert URL redirects to /monitors/11307334/) | Last 7 days | monitor name, chart, Detect panel (sum of cache_read, where span.op:gen_ai.chat, interval 1 hour, high below 250000, resolved above or equal to 250000), environment baseline, issue CACHE-BREAKER-AGENT-5 ongoing, last opened Dec 17, 4:47 PM | open only because the project is idle (hourly cached sum 0) |
| 14 | 14-alert-fixed.png | Monitors, Metric, 11307431 (/monitors/11307431/) | Last 7 days | same panel, environment fixed, chart spike from the Dec 16 fixed run above 250000, issue CACHE-BREAKER-AGENT-6 ongoing, last opened Dec 17, 4:57 PM | same idle-hour caveat |
| 15 | 15-explore-cache-by-environment.png | Explore, Traces | Dec 16, 4:10 PM to 5:10 PM UTC, span.op:gen_ai.chat, sum input tokens and sum cache_read, group by environment | aggregates table | displayed rounded: input 1.2M / 1.2M; cache_read 690K fixed, 12K baseline (exact 1,221,083 / 12,023 and 1,273,505 / 690,746) |
