"""Builds report.md + PNG charts for one experiment run directory.

  python -m cache_breaker.report results/real/<run_id>
  python -m cache_breaker.report --latest            # newest run under results/real
  python -m cache_breaker.report --latest --mock     # newest run under results/mock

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

ROOT = Path(__file__).resolve().parent.parent
COLORS = {"baseline": "#d1495b", "fixed": "#2e86ab"}


def pct_delta(b: float, f: float) -> str:
    if b == 0:
        return "n/a"
    return f"{(f - b) / b * 100:+.1f}%"


def mean(xs):
    return st.mean(xs) if xs else 0.0


def summarise(sessions: list[dict], turns: list[dict]) -> dict:
    n = len(sessions)
    tot = lambda k: sum(s[k] for s in sessions)
    inp, cac = tot("input_tokens"), tot("cached_tokens")
    later = [t for t in turns if t["turn"] >= 2]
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
        "cost_total": tot("cost_usd"),
        "cost_per_session": tot("cost_usd") / n if n else 0.0,
        "latency_per_session_s": mean([s["latency_ms"] for s in sessions]) / 1000,
        "latency_per_turn_ms": mean([t["latency_ms"] for t in turns]),
        "latency_per_turn_p50_ms": st.median([t["latency_ms"] for t in turns]) if turns else 0.0,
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
    meta, sessions, turns = data["meta"], data["sessions"], data["turns"]
    mock = meta["mock"]
    variants = [v for v in ("baseline", "fixed") if any(s["variant"] == v for s in sessions)]
    summ = {v: summarise([s for s in sessions if s["variant"] == v], [t for t in turns if t["variant"] == v]) for v in variants}
    charts = run_dir / "charts"
    charts.mkdir(exist_ok=True)
    tag = " [MOCK DATA]" if mock else ""

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for v in variants:
        xs, ys = per_turn(turns, v, "cached_ratio")
        ax.plot(xs, [y * 100 for y in ys], marker="o", label=v, color=COLORS[v], linewidth=2)
    ax.set(xlabel="Conversation turn", ylabel="Cached input tokens (% of input)", ylim=(-3, 103),
           title=f"Prompt-cache hit ratio per turn ({meta['model']}){tag}")
    ax.grid(alpha=0.3)
    ax.legend()
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "cached_ratio_per_turn.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    width = 0.4
    for k, v in enumerate(variants):
        ss = sorted([s for s in sessions if s["variant"] == v], key=lambda s: s["session_idx"])
        ax.bar([s["session_idx"] + (k - 0.5) * width for s in ss], [s["cost_usd"] for s in ss], width=width,
               label=v, color=COLORS[v])
    ax.set(xlabel="Session", ylabel="Cost per 8-turn session (USD)", title=f"Cost per session{tag}")
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "cost_per_session.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for v in variants:
        xs, ys = per_turn(turns, v, "latency_ms")
        ax.plot(xs, ys, marker="o", label=v, color=COLORS[v], linewidth=2)
    ax.set(xlabel="Conversation turn", ylabel="Mean turn latency (ms)", title=f"Turn latency{tag}")
    ax.grid(alpha=0.3)
    ax.legend()
    watermark(ax, mock)
    fig.tight_layout()
    fig.savefig(charts / "latency_per_turn.png", dpi=150)
    plt.close(fig)

    L = []
    if mock:
        L += ["> **MOCK DATA — simulated model and simulated prompt cache. These are NOT real results.**", ""]
    L += [f"# Cache Breaker results: baseline vs fixed{tag}", "",
          f"- Run: `{meta['run_id']}` ({meta['data_kind']})",
          f"- Model: `{meta['model']}`, temperature {meta['temperature']}, {meta['sessions_per_variant']} sessions x {meta['turns_per_session']} turns per variant",
          f"- Static handbook: {meta['handbook_tokens_o200k']} tokens (o200k_base); prompt_cache_key `{meta['prompt_cache_key']}`",
          f"- Sentry: mode {meta['sentry_mode']}, environments {meta['sentry_environments']}, release `{meta['release']}`",
          f"- Prices: {meta['pricing_source']} (fetched {meta['pricing_fetched_on']})",
          f"- SDKs: {meta['versions']}", ""]
    rows = [
        ("Model calls (total)", "model_calls", "{:,.0f}"),
        ("Input tokens (total)", "input_tokens_total", "{:,.0f}"),
        ("Cached input tokens (total)", "cached_tokens_total", "{:,.0f}"),
        ("Uncached input tokens (total)", "uncached_input_total", "{:,.0f}"),
        ("Output tokens (total)", "output_tokens_total", "{:,.0f}"),
        ("Cache hit ratio (all turns)", "cached_ratio", "{:.1%}"),
        ("Cache hit ratio (turns 2-8)", "cached_ratio_turns_2plus", "{:.1%}"),
        ("Cost, total (USD)", "cost_total", "{:.5f}"),
        ("Cost per session (USD)", "cost_per_session", "{:.5f}"),
        ("Latency per session, mean (s)", "latency_per_session_s", "{:.2f}"),
        ("Latency per turn, mean (ms)", "latency_per_turn_ms", "{:,.0f}"),
        ("Latency per turn, p50 (ms)", "latency_per_turn_p50_ms", "{:,.0f}"),
        ("Tool calls (total)", "tool_calls_total", "{:,.0f}"),
        ("Tool errors (total)", "tool_errors_total", "{:,.0f}"),
    ]
    if len(variants) == 2:
        L += ["| Metric | Baseline | Fixed | Delta |", "|---|---:|---:|---:|"]
        for label, k, fmt in rows:
            b, fx = summ["baseline"][k], summ["fixed"][k]
            d = f"{(fx - b) * 100:+.1f} pp" if "ratio" in k else pct_delta(b, fx)
            L.append(f"| {label} | {fmt.format(b)} | {fmt.format(fx)} | {d} |")
    else:
        v = variants[0]
        L += [f"| Metric | {v} |", "|---|---:|"] + [f"| {label} | {fmt.format(summ[v][k])} |" for label, k, fmt in rows]
    L += ["", "## Cache hit ratio per turn", "", "| Turn | " + " | ".join(variants) + " |", "|---|" + "---:|" * len(variants)]
    series = {v: dict(zip(*per_turn(turns, v, "cached_ratio"))) for v in variants}
    for t in sorted({t["turn"] for t in turns}):
        L.append(f"| {t} | " + " | ".join(f"{series[v].get(t, 0):.1%}" for v in variants) + " |")
    L += ["", "## Sessions and Sentry trace IDs", "",
          "| Variant | Session | Conversation ID | Trace ID | Input | Cached | Cost (USD) |", "|---|---:|---|---|---:|---:|---:|"]
    for s in sorted(sessions, key=lambda s: (s["variant"], s["session_idx"])):
        L.append(f"| {s['variant']} | {s['session_idx']} | `{s['session_id']}` | `{s['trace_id']}` | {s['input_tokens']:,} | {s['cached_tokens']:,} | {s['cost_usd']:.5f} |")
    L += ["", "## Charts", "", "![Cache hit ratio per turn](charts/cached_ratio_per_turn.png)", "",
          "![Cost per session](charts/cost_per_session.png)", "", "![Turn latency](charts/latency_per_turn.png)", ""]
    out = run_dir / "report.md"
    out.write_text("\n".join(L))
    (run_dir / "summary.json").write_text(json.dumps({"mock": mock, "summary": summ}, indent=2))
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
