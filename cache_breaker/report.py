"""Builds report.md, summary.json and PNG charts for one experiment run directory.

  python -m cache_breaker.report results/real/<run_id>
  python -m cache_breaker.report --latest            # newest run under results/real
  python -m cache_breaker.report --latest --mock     # newest run under results/mock

Rules: every session is listed (failed ones included, with status and error). Headline metrics use
the sessions that completed all 8 turns. Per-call latency is the duration of the successful API
attempt only; pacing waits and retry back-off waits are reported separately and never mixed in.
Mock runs are watermarked "MOCK DATA" in the report and on every chart.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLORS = {"baseline": "#d1495b", "fixed": "#2e86ab"}
LIGHT = {"baseline": "#f2b8c0", "fixed": "#a9d3e6"}


def pct_delta(b: float, f: float) -> str:
    if b == 0:
        return "n/a"
    return f"{(f - b) / b * 100:+.1f}%"


def mean(xs):
    return st.mean(xs) if xs else 0.0


def pctl(xs, q):
    return float(np.percentile(xs, q)) if xs else 0.0


def summarise(sessions: list[dict], turns: list[dict], calls: list[dict]) -> dict:
    n = len(sessions)
    tot = lambda k: sum(s[k] for s in sessions)
    inp, cac = tot("input_tokens"), tot("cached_tokens")
    later = [t for t in turns if t["turn"] >= 2]
    lat = [c["latency_ms"] for c in calls]
    return {
        "sessions": n,
        "turns": len(turns),
        "model_calls": tot("model_calls"),
        "input_tokens_total": inp,
        "cached_tokens_total": cac,
        "uncached_input_total": inp - cac,
        "output_tokens_total": tot("output_tokens"),
        "cached_ratio": cac / inp if inp else 0.0,
        "cached_ratio_turns_2plus": (sum(t["cached_tokens"] for t in later) / sum(t["input_tokens"] for t in later)) if later else 0.0,
        "calls_with_cache_hit": sum(1 for c in calls if c["cached_tokens"] > 0),
        "cost_total": tot("cost_usd"),
        "cost_per_session": tot("cost_usd") / n if n else 0.0,
        "cost_per_session_sd": st.stdev([s["cost_usd"] for s in sessions]) if n > 1 else 0.0,
        "call_latency_mean_ms": mean(lat),
        "call_latency_p50_ms": pctl(lat, 50),
        "call_latency_p95_ms": pctl(lat, 95),
        "session_wall_s_mean": mean([s["latency_ms"] for s in sessions]) / 1000,
        "tool_calls_total": tot("tool_calls"),
        "tool_errors_total": tot("tool_errors"),
    }


def per_turn(turns: list[dict], variant: str, key: str):
    by = {}
    for t in turns:
        if t["variant"] == variant:
            by.setdefault(t["turn"], []).append(t)
    xs = sorted(by)
    if key == "cached_ratio":
        ys = [sum(t["cached_tokens"] for t in by[x]) / max(sum(t["input_tokens"] for t in by[x]), 1) for x in xs]
    else:
        ys = [mean([t[key] for t in by[x]]) for x in xs]
    return xs, ys


def watermark(ax, mock: bool):
    if mock:
        ax.text(0.5, 0.5, "MOCK DATA", transform=ax.transAxes, fontsize=40, color="grey", alpha=0.25,
                ha="center", va="center", rotation=20)


def build(run_dir: Path) -> Path:
    data = json.loads((run_dir / "results.json").read_text())
    meta, all_sessions, all_turns, all_calls = data["meta"], data["sessions"], data["turns"], data["calls"]
    for s in all_sessions:
        s.setdefault("status", "ok")
    mock = meta["mock"]
    ok = [s for s in all_sessions if s["status"] == "ok"]
    # Headline numbers use complete pairs only: session indexes where BOTH variants completed,
    # so N is equal per variant. Completed sessions without a partner are listed but not counted.
    idx_by_v = {v: {s["session_idx"] for s in ok if s["variant"] == v} for v in ("baseline", "fixed")}
    both = idx_by_v["baseline"] & idx_by_v["fixed"]
    paired = len({s["variant"] for s in ok}) == 2
    ok_ids = {s["session_id"] for s in ok if (s["session_idx"] in both or not paired)}
    unpaired = [s for s in ok if s["session_id"] not in ok_ids]
    sessions = [s for s in all_sessions if s["session_id"] in ok_ids]
    turns = [t for t in all_turns if t["session_id"] in ok_ids]
    calls = [c for c in all_calls if c["session_id"] in ok_ids]
    variants = [v for v in ("baseline", "fixed") if any(s["variant"] == v for s in sessions)]
    summ = {v: summarise([s for s in sessions if s["variant"] == v], [t for t in turns if t["variant"] == v],
                         [c for c in calls if c["variant"] == v]) for v in variants}
    charts = run_dir / "charts"
    charts.mkdir(exist_ok=True)
    tag = " [MOCK DATA]" if mock else ""
    nper = {v: summ[v]["sessions"] for v in variants}
    ntxt = ", ".join(f"{v} n={nper[v]}" for v in variants)

    # 1) cache-hit ratio per turn
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for v in variants:
        xs, ys = per_turn(turns, v, "cached_ratio")
        ax.plot(xs, [y * 100 for y in ys], marker="o", label=f"{v} (n={nper[v]} sessions)", color=COLORS[v], linewidth=2)
    ax.set(xlabel="Conversation turn", ylabel="Cached input tokens (% of input)", ylim=(-3, 103),
           title=f"Prompt-cache hit ratio per turn ({meta['model']}){tag}")
    ax.grid(alpha=0.3)
    ax.legend()
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "cached_ratio_per_turn.png", dpi=150)
    plt.close(fig)

    # 2) cost per session
    fig, ax = plt.subplots(figsize=(8, 4.5))
    width = 0.4
    for k, v in enumerate(variants):
        ss = sorted([s for s in sessions if s["variant"] == v], key=lambda s: s["session_idx"])
        ax.bar([s["session_idx"] + (k - 0.5) * width for s in ss], [s["cost_usd"] * 1000 for s in ss], width=width,
               label=f"{v} (mean USD {summ[v]['cost_per_session']:.4f})", color=COLORS[v])
    ax.set(xlabel="Session index (baseline and fixed run alternately)", ylabel="Equivalent paid cost per session (USD x 1000)",
           title=f"Cost per 8-turn session ({meta['model']}, paid-tier prices){tag}")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "cost_per_session.png", dpi=150)
    plt.close(fig)

    # 3) input vs cached tokens per call (visual twin of Sentry's Token Types widget)
    fig, axes = plt.subplots(1, len(variants), figsize=(11, 4.5), sharey=True, squeeze=False)
    for ax, v in zip(axes[0], variants):
        by = {}
        for s in sessions:
            if s["variant"] != v:
                continue
            cs = sorted([c for c in calls if c["session_id"] == s["session_id"]], key=lambda c: (c["turn"], c["call_idx"]))
            for pos, c in enumerate(cs, start=1):
                by.setdefault(pos, []).append(c)
        xs = sorted(by)
        cached = [mean([c["cached_tokens"] for c in by[x]]) for x in xs]
        uncached = [mean([c["input_tokens"] - c["cached_tokens"] for c in by[x]]) for x in xs]
        ax.bar(xs, cached, color=COLORS[v], label="cached input (cache_read)")
        ax.bar(xs, uncached, bottom=cached, color=LIGHT[v], label="uncached input")
        ax.set(title=f"{v}: {summ[v]['cached_ratio']:.1%} of input tokens cached", xlabel="Model call # within session (mean over sessions)")
        ax.grid(axis="y", alpha=0.3)
        ax.legend(loc="upper left")
        watermark(ax, mock)
    axes[0][0].set_ylabel("Input tokens per call")
    fig.suptitle(f"Input vs cached tokens per model call ({meta['model']}){tag}")
    fig.tight_layout()
    fig.savefig(charts / "tokens_per_call.png", dpi=150)
    plt.close(fig)

    # 4) per-call latency distribution (successful attempt only)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    lat = [[c["latency_ms"] / 1000 for c in calls if c["variant"] == v] for v in variants]
    bp = ax.boxplot(lat, tick_labels=[f"{v}\np50 {summ[v]['call_latency_p50_ms']/1000:.2f}s, p95 {summ[v]['call_latency_p95_ms']/1000:.2f}s" for v in variants],
                    patch_artist=True, showfliers=True)
    for patch, v in zip(bp["boxes"], variants):
        patch.set_facecolor(LIGHT[v])
    ax.set(ylabel="Model call latency (s), retry waits excluded", title=f"Per-call latency ({meta['model']}){tag}")
    ax.grid(axis="y", alpha=0.3)
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "latency_per_call.png", dpi=150)
    plt.close(fig)

    L = []
    if mock:
        L += ["> **MOCK DATA: simulated model and simulated prompt cache. These are NOT real results.**", ""]
    L += [f"# Cache Breaker results: baseline vs fixed{tag}", "",
          f"- Run: `{meta['run_id']}` ({meta['data_kind']}), {meta.get('started_utc')} to {meta.get('finished_utc')} (UTC)",
          f"- Model: `{meta['model']}`, temperature {meta['temperature']}, thinking_level {meta.get('thinking_level')}; target {meta['sessions_per_variant']} sessions x {meta['turns_per_session']} turns per variant, variants alternated B, F, B, F",
          f"- Sessions used for the metrics below (complete baseline/fixed pairs only): {ntxt}. Sessions attempted: {len(all_sessions)} (failed: {sum(1 for s in all_sessions if s['status'] != 'ok')}; completed but unpaired, excluded: {len(unpaired)})",
          f"- Static handbook: {meta['handbook_tokens_o200k']} tokens (o200k_base)",
          f"- Sentry: mode {meta['sentry_mode']}, environments {meta['sentry_environments']}, release `{meta['release']}`",
          f"- Prices: {meta['pricing_source']} (fetched {meta['pricing_fetched_on']}); cost = equivalent paid Standard-tier cost (the run itself used the free tier)",
          f"- SDKs: {meta['versions']}", ""]
    if meta.get("pace_s"):
        L.insert(-1, f"- Pacing: at least {meta['pace_s']} s between request starts (max {60/meta['pace_s']:.0f} RPM; free-tier limit 15 RPM)")
    if meta.get("stopped_early"):
        L.insert(-1, f"- **Run stopped early: {meta['stopped_early']}**")
    rows = [
        ("Sessions (completed)", "sessions", "{:,.0f}"),
        ("Model calls", "model_calls", "{:,.0f}"),
        ("Input tokens", "input_tokens_total", "{:,.0f}"),
        ("Cached input tokens (cache_read)", "cached_tokens_total", "{:,.0f}"),
        ("Uncached input tokens", "uncached_input_total", "{:,.0f}"),
        ("Output tokens (incl. thinking)", "output_tokens_total", "{:,.0f}"),
        ("Cache hit ratio (cached / input)", "cached_ratio", "{:.1%}"),
        ("Cache hit ratio, turns 2-8", "cached_ratio_turns_2plus", "{:.1%}"),
        ("Model calls with any cache hit", "calls_with_cache_hit", "{:,.0f}"),
        ("Cost, total (USD)", "cost_total", "{:.5f}"),
        ("Cost per session, mean (USD)", "cost_per_session", "{:.5f}"),
        ("Cost per session, std dev (USD)", "cost_per_session_sd", "{:.5f}"),
        ("Per-call latency, p50 (ms)", "call_latency_p50_ms", "{:,.0f}"),
        ("Per-call latency, p95 (ms)", "call_latency_p95_ms", "{:,.0f}"),
        ("Per-call latency, mean (ms)", "call_latency_mean_ms", "{:,.0f}"),
        ("Session wall time incl. pacing + retry waits, mean (s)", "session_wall_s_mean", "{:.1f}"),
        ("Tool calls", "tool_calls_total", "{:,.0f}"),
        ("Tool errors", "tool_errors_total", "{:,.0f}"),
    ]
    if len(variants) == 2:
        L += ["| Metric | Baseline | Fixed | Delta |", "|---|---:|---:|---:|"]
        for label, k, fmt in rows:
            b, fx = summ["baseline"][k], summ["fixed"][k]
            d = f"{(fx - b) * 100:+.1f} pp" if "ratio" in k else ("" if k in ("sessions",) else pct_delta(b, fx))
            L.append(f"| {label} | {fmt.format(b)} | {fmt.format(fx)} | {d} |")
    else:
        v = variants[0]
        L += [f"| Metric | {v} |", "|---|---:|"] + [f"| {label} | {fmt.format(summ[v][k])} |" for label, k, fmt in rows]

    rt = meta.get("retries") or meta.get("rate_limit_429") or {}
    ev = rt.get("events", []) if isinstance(rt, dict) else []
    def ev_variant(e):
        return e.get("variant") or ("baseline" if "baseline" in e.get("session_id", "") else "fixed")
    L += ["", "## Retries (recorded separately; never included in latency)", "",
          "| Variant | 429 retries | 5xx/transient retries | transient back-off wait (s) |", "|---|---:|---:|---:|"]
    for v in ("baseline", "fixed"):
        e4 = [e for e in ev if e.get("kind") == "429" and ev_variant(e) == v]
        et = [e for e in ev if e.get("kind") == "transient" and ev_variant(e) == v]
        L.append(f"| {v} | {len(e4)} | {len(et)} | {sum(e.get('wait_s', 0) for e in et):.1f} |")
    if isinstance(rt, dict) and "pacing_wait_s" in rt:
        L += ["", f"Requests sent (including retries): {meta.get('requests_sent')}. 429 back-off wait total: {rt.get('wait_s_429', 0):.0f} s. Pacing wait total: {rt['pacing_wait_s']:.0f} s."]

    L += ["", "## Cache hit ratio per turn (completed sessions)", "", "| Turn | " + " | ".join(variants) + " |", "|---|" + "---:|" * len(variants)]
    series = {v: dict(zip(*per_turn(turns, v, "cached_ratio"))) for v in variants}
    for t in sorted({t["turn"] for t in turns}):
        L.append(f"| {t} | " + " | ".join(f"{series[v].get(t, 0):.1%}" for v in variants) + " |")
    L += ["", "## All sessions (including failed attempts)", "",
          "| Order | Variant | Session | Attempt | Status | Conversation ID | Trace ID | Calls | Input | Cached | Cached % | Cost (USD) |",
          "|---:|---|---:|---:|---|---|---|---:|---:|---:|---:|---:|"]
    for k, s in enumerate(all_sessions, start=1):
        st_ = s["status"] if s["status"] == "ok" else f"**{s['status']}** (turn {s.get('failed_at_turn')}: {s.get('error', '')[:60]})"
        L.append(f"| {k} | {s['variant']} | {s['session_idx']} | {s.get('attempt', 1)} | {st_} | `{s['session_id']}` | `{s['trace_id']}` | {s['model_calls']} | {s['input_tokens']:,} | {s['cached_tokens']:,} | {s['cached_ratio']:.1%} | {s['cost_usd']:.5f} |")
    L += ["", "## Charts", "",
          "![Cache hit ratio per turn](charts/cached_ratio_per_turn.png)", "",
          "![Cost per session](charts/cost_per_session.png)", "",
          "![Input vs cached tokens per call](charts/tokens_per_call.png)", "",
          "![Per-call latency](charts/latency_per_call.png)", ""]
    out = run_dir / "report.md"
    out.write_text("\n".join(L))
    (run_dir / "summary.json").write_text(json.dumps({"mock": mock, "summary": summ,
                                                       "sessions_attempted": len(all_sessions),
                                                       "sessions_unpaired_excluded": [x["session_id"] for x in unpaired],
                                                       "sessions_failed": [s["session_id"] for s in all_sessions if s["status"] != "ok"]}, indent=2))
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("run_dir", nargs="?")
    p.add_argument("--latest", action="store_true")
    p.add_argument("--mock", action="store_true")
    a = p.parse_args()
    if a.latest or not a.run_dir:
        base = ROOT / "results" / ("mock" if a.mock else "real")
        runs = sorted(d for d in base.iterdir() if (d / "results.json").exists())
        if not runs:
            raise SystemExit(f"no runs under {base}")
        run_dir = runs[-1]
    else:
        run_dir = Path(a.run_dir)
    print(build(run_dir))


if __name__ == "__main__":
    main()
