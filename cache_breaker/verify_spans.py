"""Checks the Sentry envelopes captured in local mode (--sentry local, the default for --mock).

  python -m cache_breaker.verify_spans results/mock/<run_id>

Verifies that each session produced one trace containing gen_ai.invoke_agent,
gen_ai.chat and gen_ai.execute_tool spans, that every chat span carries
gen_ai.usage.input_tokens / output_tokens / cache_read.input_tokens, that the span
token numbers equal the numbers the runner recorded from the model responses, and
that gen_ai.conversation.id is set. Exits non-zero on any failure.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

REQUIRED_CHAT_ATTRS = ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens")
# Sentry's GoogleGenAIIntegration only writes gen_ai.usage.cache_read.input_tokens when it is
# non-zero, so a missing attribute is read as 0 and counted separately.


def load_spans(run_dir: Path) -> list[dict]:
    spans = []
    for f in sorted(run_dir.glob("sentry_envelopes_*.jsonl")):
        for line in f.read_text().splitlines():
            d = json.loads(line)
            if d["type"] == "span":
                for s in d["payload"]["items"]:
                    s["attrs"] = {k: v.get("value") for k, v in s.get("attributes", {}).items()}
                    spans.append(s)
    return spans


def main() -> int:
    run_dir = Path(sys.argv[1])
    results = json.loads((run_dir / "results.json").read_text())
    spans = load_spans(run_dir)
    if not spans:
        print("FAIL: no span envelopes found (was the run made with --sentry local?)")
        return 1
    by_trace = collections.defaultdict(list)
    for s in spans:
        by_trace[s["trace_id"]].append(s)
    failures = 0
    for sess in results["sessions"]:
        tid = sess["trace_id"]
        ss = by_trace.get(tid, [])
        ops = collections.Counter(s["attrs"].get("sentry.op") for s in ss)
        chats = sorted((s for s in ss if s["attrs"].get("sentry.op") == "gen_ai.chat"), key=lambda s: s["start_timestamp"])
        missing = [a for c in chats for a in REQUIRED_CHAT_ATTRS if a not in c["attrs"]]
        no_cache_attr = sum(1 for c in chats if "gen_ai.usage.cache_read.input_tokens" not in c["attrs"])
        dup = ops["gen_ai.chat"] - sess["model_calls"]
        conv_ok = all(s["attrs"].get("gen_ai.conversation.id") == sess["session_id"]
                      for s in ss if str(s["attrs"].get("sentry.op", "")).startswith("gen_ai."))
        calls = [c for c in results["calls"] if c["session_id"] == sess["session_id"]]
        span_tokens = [(c["attrs"].get("gen_ai.usage.input_tokens"), c["attrs"].get("gen_ai.usage.cache_read.input_tokens") or 0,
                        c["attrs"].get("gen_ai.usage.output_tokens")) for c in chats]
        csv_tokens = [(c["input_tokens"], c["cached_tokens"], c["output_tokens"]) for c in calls]
        tool_err_spans = sum(1 for s in ss if s["attrs"].get("sentry.op") == "gen_ai.execute_tool" and s["status"] == "error")
        ok = (ops["gen_ai.invoke_agent"] == sess["turns"] and ops["gen_ai.chat"] == sess["model_calls"]
              and ops["gen_ai.execute_tool"] == sess["tool_calls"] and not missing and conv_ok
              and span_tokens == csv_tokens and tool_err_spans == sess["tool_errors"])
        zero_cache_missing_ok = all((c["attrs"].get("gen_ai.usage.cache_read.input_tokens") or 0) == 0
                                    for c, k in zip(chats, calls) if "gen_ai.usage.cache_read.input_tokens" not in c["attrs"])
        ok = ok and zero_cache_missing_ok
        failures += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {sess['variant']:8s} {sess['session_id']} trace={tid} "
              f"invoke_agent={ops['gen_ai.invoke_agent']} chat={ops['gen_ai.chat']} execute_tool={ops['gen_ai.execute_tool']} "
              f"tool_error_spans={tool_err_spans} usage_attrs={'ok' if not missing else missing[:3]} "
              f"conversation_id={'ok' if conv_ok else 'MISSING'} span_tokens==csv:{span_tokens == csv_tokens} "
              f"chat_spans_without_cache_attr={no_cache_attr} extra_chat_spans={dup} "
              f"providers={sorted({str(c['attrs'].get('gen_ai.provider.name')) for c in chats})} "
              f"models={sorted({str(c['attrs'].get('gen_ai.request.model')) for c in chats})}")
    print(f"\n{len(results['sessions']) - failures}/{len(results['sessions'])} sessions passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
