# Screenshot checklist

Org `individual-es`, project `cache-breaker-agent`. For every dashboard shot, set the date range to the run window **2026-12-16 17:10 to 18:10 WAT (UTC+1), i.e. 2026-12-16 16:10 to 17:10 UTC** (absolute range). Numbers to look for come from evidence.md. Shots 1-8 map to the placeholders in post.md.

| # | Open | Filter / action | Must be visible | Matching numbers |
|---:|---|---|---|---|
| 1 | Dashboards → AI Agents → Overview | date range = run window, project cache-breaker-agent, all environments | Agent Runs, LLM Calls, Tokens Used widgets, and the traces table with the Total Cost column | 28 session traces (20 completed, 8 failed); LLM calls ≈ 337 successful plus 100 error chat spans from retries and failed attempts |
| 2 | Dashboards → AI Agents → Models | environment:baseline | Token Types widget (and Model Cost) | cached ≈ 6,008 of 997,466 input (0.6%); Sentry cost USD 0.38118 |
| 3 | Dashboards → AI Agents → Models | environment:fixed | the same widgets | cached ≈ 565,722 of 1,033,769 (54.7%); Sentry cost USD 0.24060 |
| 4 | https://individual-es.sentry.io/explore/traces/trace/d5f6fd99f2914d259abde86eb5a687a3 | AI Spans tab | span tree: support_session baseline → invoke_agent ×8 → chat / execute_tool | 15 chat spans, 7 tool spans, 1 red tool span |
| 5 | same trace | turn 2, first `chat gemini-3.5-flash-lite` span → attributes | `gen_ai.usage.input_tokens`, no `gen_ai.usage.cache_read.input_tokens`, `gen_ai.system_instructions` starting with 'Current time:' | input 6,181, cached 0, response id `I7gia4SmE67b1sgPi8uZKA` |
| 6 | https://individual-es.sentry.io/explore/traces/trace/c29fdaf2dd2d42efa83d22039e446450 | turn 2, first chat span → attributes | `gen_ai.usage.cache_read.input_tokens` and system instructions starting with the handbook title | input 6,619, cached 4,044, response id `b7gia82JKenQ0_gPwZ3pkQU` |
| 7 | Explore → Agents → Conversations | date range = run window; optional: environment filter | list with Messages, Errors, Cost, Tools columns | 28 conversations (20 completed); `cb-baseline-00-be0668b1` cost ≈ USD 0.03972, `cb-fixed-00-71b6abdc` cost ≈ USD 0.02504 |
| 8 | Conversation detail `/explore/agents/conversations/cb-baseline-00-be0668b1/` (or search `cb-baseline-00-be0668b1` in Conversations) | Transcript tab, scroll to turn 5 | failed `lookup_order` row in error styling, argument KC-99999, result order_not_found | 1 error in the header |
| 9 | Dashboards → AI Agents → Tools | date range = run window | Tool Calls and Tool Errors widgets; lookup_order row | lookup_order errors = 22 |
| 10 | https://individual-es.sentry.io/explore/traces/trace/d5f6fd99f2914d259abde86eb5a687a3 → a chat span → 'View in Full Trace' | full trace view | the http.client child span under each chat span (POST generativelanguage.googleapis.com) with durations | per-call p50 baseline 2,196 ms vs fixed 2,864 ms (whole run) |
| 11 | Issues | project cache-breaker-agent, date range = run window | the 429 / 503 errors captured during retries (if any), linked to their traces | see the retries line in evidence.md |
| 12 (optional) | Explore → Traces | query span.op:gen_ai.chat, group or visualize by environment, sum of gen_ai.usage.cache_read.input_tokens | one chart with baseline vs fixed cache-read tokens | same totals as shots 2/3 |

Tips: hide the browser bookmarks bar, use a 1440 px wide window, crop to the widget, and keep the environment and date range filters visible in the shot so judges can see what was filtered.
