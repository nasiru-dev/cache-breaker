# Rewrite notes: submission/post.md

Storytelling rewrite. Word count: 3,548 before, 4,129 after (wc -w).

## New structure

Front matter (unchanged: title, published: false, tags: devchallenge, sentrychallenge), the challenge line, then a new three-paragraph hook.

1. ## What I Built: Kes, the setup list, the "Current time | request_id" bug, the controlled experiment.
2. ## Demo: unchanged, including the VIDEO TODO and the note that the video is built from real browser captures.
3. ## Code: unchanged.
4. ## How I Traced My Agent with Sentry: the SDK setup, unchanged, then a new subsection "Following the clues":
   - Clue 1, the dashboards: screenshots 01, 02, 03, 12, 15.
   - Clue 2, one chat span: screenshots 04, 10, 05.
   - Clue 3, the first line of the system prompt: screenshot 05b.
   - The fix: the diff that moves the line to the end of the user message.
   - Clue 4, the same span after the fix: screenshots 06, 06b (cache_read 4,044 of 6,619).
5. ## What the Traces Showed
   - 1. How the agent performs: per-session table, answer-quality check, and a short results summary.
   - 2. What went wrong: the cache_read attribute and the chart of cached ratio per turn.
   - 3. How I fixed it: results table, savings, bootstrap CIs, cost chart, honest limits.
6. ## Traces and Screenshots: private-org note and trace IDs, a pointer to where the screenshots now sit, the tokens-per-call and latency charts, and the dashboard reconciliation.
7. ## Bonus: conversations, the KC-99999 tool error, retries, wasted tokens and the two per-environment alerts with screenshots 13 and 14, then a new "A checklist for your own agents" takeaway.

## What moved

- Screenshots 01, 02, 03, 04, 05, 05b, 06, 06b, 10, 12 and 15 moved from "Traces and Screenshots" to the matching clue in "How I Traced My Agent with Sentry". Screenshot 15 was also shown under the alerts in Bonus; it now appears once, under Clue 1.
- The fix diff moved from "3. How I fixed it" into the clue trail. Section 3 now refers back to it and keeps the results.
- Screenshots 07, 08, 09, 11, 13, 14 and all charts stayed in their sections.
- Two sentences that said "below" now say "in this post", because the screenshots are no longer all below them: the private-org note and the DEV NOTE comment.
- One hook phrase was changed from the suggested "every tool call succeeds": every completed session has one failed lookup_order call (the KC-99999 typo), so the hook says "the tool calls that fail are the expected ones".

## Known caption mismatch

The caption of screenshot 01 says "The headline numbers in the table above come from the 9 completed pairs only." That table is now further down, in "What the Traces Showed". The caption was kept verbatim as required.

## Preserved content checklist

- [x] All 7 template headings, in order, plus the front matter with published: false and tags devchallenge, sentrychallenge
- [x] All 22 images present exactly once, with identical alt text
- [x] All 15 italic captions verbatim
- [x] All 4 code blocks verbatim (init, tool span, prompt example, fix diff)
- [x] All 21 table rows verbatim
- [x] Every number in the new post exists in the old post; each was re-checked against evidence.md or the results (per-session means 110,830 / 114,863 / 3,714 / 3,698 from sessions.csv; USD 15.62 per 1,000 and 58,157 tokens per conversation recomputed)
- [x] Controlled experiment: 9 sessions each, 8 turns, 270 model calls, alternating; target 10, N = 9 complete pairs
- [x] N = 9 is small (bootstrap paragraph)
- [x] Failed attempts, 503 retries and quota disclosure
- [x] Latency trade-off: p50 2,196 ms vs 2,864 ms, p50 +30.4%, no latency win claimed
- [x] Private-org note with plain trace IDs
- [x] Answer-quality parity, 45 of 45 each, with the rubric caveat
- [x] Per-environment alerts as sum-based stand-ins (250,000), created after the runs, retroactive check, idle-hour firing disclosure
- [x] Free-tier implicit caching disclosure
- [x] Video built from real browser captures (Demo comment)
- [x] Dashboard reconciliation table and window-edge note
- [x] Baseline not exactly zero; equivalent cost, not money spent; it is a demo
- [x] VIDEO TODO in post.md and post.dev.md

## post.dev.md

Same text as post.md, with every relative image path replaced by https://raw.githubusercontent.com/nasiru-dev/cache-breaker/master/submission/<path>.
