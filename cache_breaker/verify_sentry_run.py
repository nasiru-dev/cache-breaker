"""Checks a REAL run against what Sentry actually stored (spans dataset via the Sentry API).

  python -m cache_breaker.verify_sentry_run results/real/<run_id>

Needs the Sentry CLI (`sentry`) logged in. For every session (failed attempts included) it compares:
  - span counts: invoke_agent == completed turns, successful gen_ai.chat == model calls,
    execute_tool == tool calls, execute_tool with status error == tool errors
  - each gen_ai.chat span (matched by gen_ai.response.id) vs calls.csv:
    gen_ai.usage.input_tokens, gen_ai.usage.output_tokens, gen_ai.usage.cache_read.input_tokens (missing = 0)
  - gen_ai.conversation.id == session id, environment == variant, gen_ai.provider.name, model
  - Sentry's gen_ai.cost.total_tokens (summed) vs our locally computed cost
  - gen_ai.chat spans with status error vs retries recorded by the harness
Writes sentry_check.json and sentry_check.md into the run directory.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

ORG = "individual-es"
FIELDS = ["span_id", "span.op", "span.status", "environment", "trace", "gen_ai.response.id", "gen_ai.conversation.id",
          "gen_ai.provider.name", "gen_ai.request.model", "gen_ai.tool.name",
          "tags[gen_ai.usage.input_tokens,number]", "tags[gen_ai.usage.output_tokens,number]",
          "tags[gen_ai.usage.cache_read.input_tokens,number]", "tags[gen_ai.cost.total_tokens,number]"]


def query_trace(trace_id: str) -> list[dict]:
    rows, cursor = [], None
    while True:
        params = [("dataset", "spans"), ("statsPeriod", "7d"), ("project", "-1"), ("per_page", "100"),
                  ("query", f"trace:{trace_id} span.op:[gen_ai.invoke_agent,gen_ai.chat,gen_ai.execute_tool]")]
        params += [("field", f) for f in FIELDS]
        if cursor:
            params.append(("cursor", cursor))
        url = f"/api/0/organizations/{ORG}/events/?" + urllib.parse.urlencode(params)
        out = subprocess.run(["sentry", "api", url, "--json"], capture_output=True, text=True, timeout=120)
        doc = json.loads(out.stdout)
        body = doc.get("body", doc)
        data = body.get("data", [])
        rows += data
        link = (doc.get("headers") or {}).get("link", "")
        if len(data) < 100 or 'results="true"' not in link.split(",")[-1]:
            break
        cursor = link.split(",")[-1].split("cursor=")[-1].split(">")[0].strip('"; ')
    return rows


def num(x):
    return 0 if x in (None, "") else float(x)


def check_session(s: dict, calls: list[dict], tool_calls: list[dict], events: list[dict]) -> dict:
    rows = query_trace(s["trace_id"])
    chat = [r for r in rows if r["span.op"] == "gen_ai.chat"]
    chat_ok = [r for r in chat if r.get("span.status") != "error"]
    chat_err = [r for r in chat if r.get("span.status") == "error"]
    inv = [r for r in rows if r["span.op"] == "gen_ai.invoke_agent"]
    tools = [r for r in rows if r["span.op"] == "gen_ai.execute_tool"]
    tool_err = [r for r in tools if r.get("span.status") == "error"]
    my_calls = {c["response_id"]: c for c in calls if c["session_id"] == s["session_id"]}
    my_tools = [t for t in tool_calls if t["session_id"] == s["session_id"]]
    my_retries = [e for e in events if e.get("session_id") == s["session_id"]]
    mism, matched = [], 0
    for r in chat_ok:
        c = my_calls.get(r.get("gen_ai.response.id"))
        if c is None:
            mism.append(f"chat span {r['span_id']} has no matching call")
            continue
        got = (num(r["tags[gen_ai.usage.input_tokens,number]"]), num(r["tags[gen_ai.usage.output_tokens,number]"]),
               num(r["tags[gen_ai.usage.cache_read.input_tokens,number]"]))
        want = (c["input_tokens"], c["output_tokens"], c["cached_tokens"])
        if tuple(int(g) for g in got) != tuple(int(w) for w in want):
            mism.append(f"{c['response_id']}: sentry {got} vs csv {want}")
        else:
            matched += 1
    turns_done = len({c["turn"] for c in my_calls.values()})
    sentry_cost = sum(num(r["tags[gen_ai.cost.total_tokens,number]"]) for r in chat_ok)
    convs = sorted({r.get("gen_ai.conversation.id") for r in chat})
    envs = sorted({r.get("environment") for r in rows})
    res = {
        "session_id": s["session_id"], "variant": s["variant"], "status": s.get("status", "ok"), "trace_id": s["trace_id"],
        "spans_found": len(rows),
        "invoke_agent": len(inv), "turns_expected": turns_done if s.get("status", "ok") == "ok" else f">={turns_done}",
        "chat_ok": len(chat_ok), "calls_expected": len(my_calls), "chat_error_spans": len(chat_err), "retries_recorded": len(my_retries),
        "execute_tool": len(tools), "tools_expected": len(my_tools),
        "tool_error_spans": len(tool_err), "tool_errors_expected": sum(1 for t in my_tools if not t["ok"]),
        "token_matches": matched, "token_mismatches": mism,
        "conversation_ids": convs, "environments": envs,
        "providers": sorted({r.get("gen_ai.provider.name") for r in chat}), "models": sorted({r.get("gen_ai.request.model") for r in chat_ok}),
        "sentry_cost_usd": round(sentry_cost, 8),
        "our_cost_usd": round(sum(c["cost_usd"] for c in my_calls.values()), 8),
    }
    failed = s.get("status", "ok") != "ok"
    # a failed session ends with one more error chat span than retries: the final attempt that was not retried
    # events without wait_s (e.g. the daily-quota 429) were not retried: that call IS the final error span
    retried = [e for e in my_retries if e.get("wait_s") is not None]
    expected_err = len(retried) + (1 if failed else 0)
    res["chat_error_spans_expected"] = expected_err
    ok = (not mism and matched == len(my_calls) and len(tools) == len(my_tools)
          and res["tool_error_spans"] == res["tool_errors_expected"]
          and convs == [s["session_id"]] and envs == [s["variant"]] and abs(sentry_cost - res["our_cost_usd"]) < 1e-6
          and len(chat_err) == expected_err)
    if s.get("status", "ok") == "ok":
        ok = ok and len(inv) == turns_done == 8
    res["ok"] = bool(ok)
    return res


def main() -> None:
    run_dir = Path(sys.argv[1])
    data = json.loads((run_dir / "results.json").read_text())
    events = ((data["meta"].get("retries") or data["meta"].get("rate_limit_429") or {}).get("events") or [])
    out = []
    for s in data["sessions"]:
        r = check_session(s, data["calls"], data["tool_calls"], events)
        out.append(r)
        print(("OK  " if r["ok"] else "FAIL"), r["variant"], r["session_id"], r["trace_id"], f"spans={r['spans_found']}",
              f"invoke_agent={r['invoke_agent']} chat_ok={r['chat_ok']}/{r['calls_expected']} chat_err={r['chat_error_spans']}/expected={r['chat_error_spans_expected']}",
              f"tools={r['execute_tool']}/{r['tools_expected']} tool_err={r['tool_error_spans']}/{r['tool_errors_expected']}",
              f"tokens_match={r['token_matches']}/{r['calls_expected']} cost sentry={r['sentry_cost_usd']:.6f} ours={r['our_cost_usd']:.6f}",
              f"env={r['environments']} conv_ok={r['conversation_ids'] == [r['session_id']]}", flush=True)
        if r["token_mismatches"]:
            print("     mismatches:", r["token_mismatches"][:5])
        time.sleep(0.5)
    (run_dir / "sentry_check.json").write_text(json.dumps(out, indent=2))
    n_ok = sum(r["ok"] for r in out)
    L = ["# Sentry span check (spans dataset, queried via the Sentry API)", "",
         f"{n_ok}/{len(out)} sessions passed all checks.", "",
         "| Variant | Status | Trace | invoke_agent | chat ok / calls | chat error spans / expected (retries + final failure) | tools | tool errors | token match | Sentry gen_ai.cost (USD) | our cost (USD) | OK |",
         "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in out:
        L.append(f"| {r['variant']} | {r['status']} | {r['trace_id']} | {r['invoke_agent']} | {r['chat_ok']}/{r['calls_expected']} | "
                 f"{r['chat_error_spans']}/{r['chat_error_spans_expected']} | {r['execute_tool']}/{r['tools_expected']} | {r['tool_error_spans']}/{r['tool_errors_expected']} | "
                 f"{r['token_matches']}/{r['calls_expected']} | {r['sentry_cost_usd']:.6f} | {r['our_cost_usd']:.6f} | {'yes' if r['ok'] else 'NO'} |")
    (run_dir / "sentry_check.md").write_text("\n".join(L) + "\n")
    print(f"\n{n_ok}/{len(out)} sessions passed; wrote {run_dir}/sentry_check.md")


if __name__ == "__main__":
    main()
