# Demo walkthrough script: Cache Breaker (75 s, browser only, text overlays, no voiceover)

Record display `:3` with x11grab, for example:

```bash
ffmpeg -f x11grab -video_size 1440x900 -framerate 30 -i :3 -t 80 -c:v libx264 -pix_fmt yuv420p walkthrough_raw.mp4
```

(Adjust `-video_size` to the actual display size: `xdpyinfo -display :3 | grep dimensions`.) ffmpeg 7.1.6 is installed at /usr/bin/ffmpeg.

**Before recording**
- Browser window maximised, bookmarks bar hidden, zoom 100%. Signed in to Sentry (org `individual-es`).
- Open these tabs in order, so switching is one keystroke (Ctrl+Tab or Ctrl+1..6):
  1. `file:///workspace/sentry-challenge/submission/demo/smoke_replay_14s.mp4` (the 71 s smoke replay sped up 5x to 14.3 s; it starts with the "REPLAY of a real run" label). Keep it paused at 0:00.
  2. `https://individual-es.sentry.io/explore/traces/trace/d5f6fd99f2914d259abde86eb5a687a3?tab=ai-spans&node=span-a7d9be94ace6760b`
  3. `https://individual-es.sentry.io/explore/traces/trace/c29fdaf2dd2d42efa83d22039e446450?tab=ai-spans&node=span-9f3c373fc755d361`
  4. `https://individual-es.sentry.io/dashboard/11121717/?project=4512611809361920&start=2026-12-16T16:10:00&end=2026-12-16T17:10:00&environment=baseline`
  5. `https://individual-es.sentry.io/dashboard/11121717/?project=4512611809361920&start=2026-12-16T16:10:00&end=2026-12-16T17:10:00&environment=fixed`
  6. `https://individual-es.sentry.io/explore/agents/conversations/cb-baseline-00-be0668b1/`
  7. `file:///workspace/sentry-challenge/submission/demo/end_card.html`
- Let every Sentry page finish loading, and check that dashboard 11121717 is **AI Agents Model Details** (confirmed with `sentry dashboard view`).
- Start the recording, then press play on tab 1. Add the caption lines afterwards as text overlays (or burn them in with ffmpeg `drawtext`), timed as below.

| # | Time | Dur | Open (tab) | What to do | On-screen caption |
|---:|---|---:|---|---|---|
| 1 | 0:00–0:14 | 14 s | Tab 1: `file:///workspace/sentry-challenge/submission/demo/smoke_replay_14s.mp4` | Press play. Let it run to the end (14.3 s). Baseline lines show `cached=None`; fixed lines show `cached=4033`, `6045`, ... Do not scroll. | "Cache Breaker: a support agent whose prompt cache silently stopped working (replay of a real run)" |
| 2 | 0:14–0:21 | 7 s | Tab 2: baseline trace, Agent Activity tab | Show the Agent Activity tree of `support_session baseline`. Scroll slowly down one screen and back. Dwell 3 s on the top of the tree. | "Every session is one Sentry trace: agent turns, model calls, tool calls" |
| 3 | 0:21–0:30 | 9 s | Tab 2, span `a7d9be94ace6760b` (already selected by the URL) | In the right panel click **Attributes**, type `tokens` in the attribute search. Hover over `gen_ai.usage.input_tokens` = 6,181 and show that there is no `cache_read` attribute (3 s). Then click **Input** and hover over the first line of System, `Current time: ... \| request_id: ...` (3 s). | "Baseline, turn 2: 6,181 input tokens, 0 cached. The prompt starts with a timestamp" |
| 4 | 0:30–0:39 | 9 s | Tab 3: fixed trace, span `9f3c373fc755d361` | Attributes filtered to `tokens`: hover over `gen_ai.usage.cache_read.input_tokens` = 4,044 and `input_tokens` = 6,619 (4 s). Click **Input**: the System text starts with "Kestrel Cycles - Customer Support Agent Handbook (v7.3)" (3 s). | "Fixed, same call: 4,044 of 6,619 tokens cached. The prompt starts with the handbook" |
| 5 | 0:39–0:45 | 6 s | Tab 4: AI Agents Model Details, environment=baseline | Hover over the **Token Types** widget legend: Cached Input Tokens 12,023 vs Input Tokens 1,221,083. Dwell. | "Model Details, baseline: almost no cached input" |
| 6 | 0:45–0:52 | 7 s | Tab 5: AI Agents Model Details, environment=fixed | Hover over the Token Types legend: Cached Input Tokens 690,746 of 1,273,505. Then hover over Model Cost $0.298 (baseline was $0.465). | "Fixed: 690K cached tokens. The 9 completed pairs: 0.6% vs 54.7% cached" |
| 7 | 0:52–1:05 | 13 s | Tab 6: conversation `cb-baseline-00-be0668b1` | Transcript tab. Scroll to turn 5, where the customer writes "Can you also check KC-99999?". Hover over the red `lookup_order  order_id: "KC-99999"` row (4 s), then scroll slightly to show the customer's correction "Sorry, typo. It's KC-10533." and the successful lookup (4 s). | "Bonus: Conversations replays the chat, including the failed lookup_order for KC-99999" |
| 8 | 1:05–1:15 | 10 s | Tab 7: `file:///workspace/sentry-challenge/submission/demo/end_card.html` | Nothing to click. Hold the end card. | (none needed; the card carries the numbers) |

**Total: 75 s.**

Notes
- Segment 1 is a replay, not a live run, and the video itself says so. It is the 17:03 WAT smoke run (1 session per variant), not the full experiment.
- The dashboard shots in segments 5–6 show window totals for all traces, including failed attempts (baseline cached 12,023 of 1,221,083; fixed 690,746 of 1,273,505). The caption deliberately quotes the headline from the 9 completed pairs (0.6% vs 54.7%). See "Dashboard reconciliation" in evidence.md.
- If page loads are slow, trim the waits in editing rather than shortening the dwell on the span attributes.

## How the final video was made

The finished demo is `submission/demo/cache_breaker_demo.mp4` (89.1 s, 1920x1080, H.264, 30 fps, silent). The x11grab screen recording could not capture the browser window, so everything after the replay was built from 21 real browser captures in `submission/demo/frames/` instead of a live recording: the 17 original viewport captures (1920x1072), the end card re-rendered from `end_card.html`, and screenshots 15, 13 and 14 (1500x945, cropped to remove the Seer panel), scaled to 1072 px high and centred on a 1920x1072 canvas. Segment 1 is still `smoke_replay_14s.mp4`, scaled and padded to 1920x1080, and it keeps its own "REPLAY of a real run" label.

Each browser frame gets a slow zoom/pan toward the value that matters in that shot (the 6,181 / 4,044 token rows, the "Current time:" line, the handbook title, the Token Types legend, Model Cost $0.298, the conversation header stats, the red `lookup_order` KC-99999 row, the "Sorry, typo" correction, the cache-read column of the Explore aggregates table, and the alert threshold and environment rows). A red outline appears around that value partway through the shot. Shots are joined with 0.4 s crossfades. The caption lines are burned in at the bottom, except for the Explore and alert segments, whose captions sit at the top left so they do not cover the aggregates table at the bottom, and a small "Real Sentry data · captured from browser" label sits in the top-right corner from segment 2 until the end card. The end card has no caption.

Rebuild with `python3 submission/demo/build_demo.py` (needs ffmpeg and Pillow). `demo_contact_sheet.png` shows 21 frames sampled from the final video, one per shot.

## Segments of the rebuilt video (89.1 s)

The table above is the original recording plan. The rebuilt video uses this order and these times (boundaries fall in the middle of the 0.4 s crossfades):

| Segment | Time | What it shows | Caption |
|---|---|---|---|
| Replay | 0:00.0–0:14.1 | Terminal replay of the 17:03 WAT smoke run | "Cache Breaker: a support agent whose prompt cache silently stopped working (replay of a real run)" |
| Baseline trace | 0:14.1–0:20.7 | Agent Activity tree, then the red failed `lookup_order` | "Every session is one Sentry trace: agent turns, model calls, tool calls" |
| Baseline span | 0:20.7–0:29.5 | Turn 2 chat span: 6,181 input tokens, no cache_read; Input starts with `Current time:` | "Baseline, turn 2: 6,181 input tokens, 0 cached. The prompt starts with a timestamp" |
| Fixed span | 0:29.5–0:38.3 | Same call: 4,044 of 6,619 cached; Input starts with the handbook | "Fixed, same call: 4,044 of 6,619 tokens cached. The prompt starts with the handbook" |
| Model Details, baseline | 0:38.3–0:44.1 | Token Types legend | "Model Details, baseline: almost no cached input" |
| Model Details, fixed | 0:44.1–0:51.1 | Token Types legend, Model Cost $0.298 | "Fixed: 690K cached tokens. The 9 completed pairs: 0.6% vs 54.7% cached" |
| Explore by environment | 0:51.1–0:57.7 | Screenshot 15: aggregates table, cache-read 690K fixed vs 12K baseline | "Explore, run window: cache-read 690K fixed vs 12K baseline" (top left) |
| Conversations | 0:57.7–1:10.1 | Conversation header, red `lookup_order` KC-99999, typo correction to KC-10533 | "Bonus: Conversations replays the chat, including the failed lookup_order for KC-99999" |
| Alerts | 1:10.1–1:19.3 | Screenshots 13 and 14: baseline and fixed monitors, threshold below 250,000, environment | "Alerts: cached-token sum below 250,000 in 1 hour" (top left) |
| End card | 1:19.3–1:29.1 | Results table, 36.9% cheaper, 95% bootstrap CI -40.6% to -32.7%, answer quality 45/45, repo link | none |
