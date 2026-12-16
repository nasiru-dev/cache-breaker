"""Pools several real runs (same code, model and settings) into one analysis directory.

  python -m cache_breaker.merge_runs results/real/<run_a> results/real/<run_b> [...] --label combined

Used when one run cannot finish all sessions (for example a long burst of 503 "high demand" errors):
a follow-up run adds sessions, and the pooled directory is analysed with the same rules (every attempt
listed, headline = complete baseline/fixed pairs only). Session indexes of later runs are shifted so they
stay unique; every row keeps its source run_id.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import datetime
from pathlib import Path

from .experiment import write_csv

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("runs", nargs="+")
    p.add_argument("--label", default="combined")
    a = p.parse_args()
    runs = [Path(r) for r in a.runs]
    out = ROOT / "results" / "real" / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + a.label)
    out.mkdir(parents=True)
    S, T, C, TC, EV, metas = [], [], [], [], [], []
    offset = 0
    for r in runs:
        d = json.loads((r / "results.json").read_text())
        m = d["meta"]
        metas.append(m)
        shift = {}
        for s in d["sessions"]:
            s = dict(s, run_id=m["run_id"], session_idx=s["session_idx"] + offset)
            shift[s["session_id"]] = s["session_idx"]
            S.append(s)
        for rows, dst in ((d["turns"], T), (d["calls"], C)):
            for x in rows:
                dst.append(dict(x, run_id=m["run_id"], session_idx=shift[x["session_id"]]))
        TC += [dict(x, run_id=m["run_id"]) for x in d["tool_calls"]]
        EV += (m.get("retries") or {}).get("events", [])
        offset = max(shift.values()) + 1 if shift else offset
        if (r / "run.log").exists():
            shutil.copy(r / "run.log", out / f"run_{m['run_id']}.log")
    m0 = dict(metas[0])
    keys = ("model", "temperature", "thinking_level", "provider", "pace_s", "turns_per_session", "handbook_tokens_o200k", "release")
    for m in metas[1:]:
        diff = [k for k in keys if m.get(k) != m0.get(k)]
        if diff:
            raise SystemExit(f"runs differ in {diff}; refusing to pool")
    m0.update({
        "run_id": out.name, "pooled_from": [m["run_id"] for m in metas],
        "started_utc": metas[0]["started_utc"], "finished_utc": metas[-1]["finished_utc"],
        "sessions_per_variant": sum(m["sessions_per_variant"] for m in metas),
        "requests_sent": sum(m.get("requests_sent") or 0 for m in metas),
        "stopped_early": "; ".join(f"{m['run_id']}: {m['stopped_early']}" for m in metas if m.get("stopped_early")),
        "retries": {
            "retries_429": sum((m.get("retries") or {}).get("retries_429", 0) for m in metas),
            "wait_s_429": round(sum((m.get("retries") or {}).get("wait_s_429", 0) for m in metas), 1),
            "retries_transient": sum((m.get("retries") or {}).get("retries_transient", 0) for m in metas),
            "wait_s_transient": round(sum((m.get("retries") or {}).get("wait_s_transient", 0) for m in metas), 1),
            "pacing_wait_s": round(sum((m.get("retries") or {}).get("pacing_wait_s", 0) for m in metas), 1),
            "events": EV,
        },
    })
    # session totals from every successful model call (older runs summed completed turns only,
    # which under-counted failed sessions)
    for x in S:
        cs = [c for c in C if c["session_id"] == x["session_id"]]
        x["model_calls"] = len(cs)
        x["input_tokens"] = sum(c["input_tokens"] for c in cs)
        x["cached_tokens"] = sum(c["cached_tokens"] for c in cs)
        x["output_tokens"] = sum(c["output_tokens"] for c in cs)
        x["cost_usd"] = round(sum(c["cost_usd"] for c in cs), 8)
        x["cached_ratio"] = round(x["cached_tokens"] / x["input_tokens"], 4) if x["input_tokens"] else 0.0
        x.setdefault("run_id", "")
    write_csv(out / "sessions.csv", S)
    write_csv(out / "turns.csv", T)
    write_csv(out / "calls.csv", C)
    (out / "run_meta.json").write_text(json.dumps(m0, indent=2))
    (out / "results.json").write_text(json.dumps({"meta": m0, "sessions": S, "turns": T, "calls": C, "tool_calls": TC}, indent=2))
    print(out)


if __name__ == "__main__":
    main()
