#!/usr/bin/env python3
"""95% bootstrap confidence intervals for the headline baseline-vs-fixed deltas.

Reads results/real/20261216-181019-combined/sessions.csv and keeps the 9 complete
baseline/fixed pairs (session indexes where both variants completed), the same
sessions as the headline numbers.

Paired bootstrap: each resample draws 9 pairs with replacement, keeping each
baseline session together with its fixed partner. 10,000 resamples, seed 20261216.
The interval is the 2.5th to 97.5th percentile of the resampled statistic.

Statistics (computed on the resample the same way as the headline):
  cost delta per session (USD)  mean fixed cost - mean baseline cost
  cost delta (%)                (mean fixed - mean baseline) / mean baseline
  uncached input delta (%)      (sum fixed uncached - sum baseline uncached) / sum baseline uncached,
                                uncached = input - cached
  cached-share difference (pp)  100 * (sum fixed cached / sum fixed input - sum baseline cached / sum baseline input)

Usage: python3 scripts/bootstrap_ci.py [--resamples 10000] [--seed 20261216] [--json]
"""
import argparse, csv, json, os, random

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(REPO, "results/real/20261216-181019-combined/sessions.csv")


def load_pairs(path):
    rows = list(csv.DictReader(open(path)))
    ok = [r for r in rows if r["status"] == "ok"]
    by_idx = {}
    for r in ok:
        by_idx.setdefault(int(r["session_idx"]), {})[r["variant"]] = r
    pairs = []
    for idx in sorted(by_idx):
        v = by_idx[idx]
        if "baseline" in v and "fixed" in v:
            pairs.append((idx, v["baseline"], v["fixed"]))
    return pairs


def stats(sample):
    b = [p[1] for p in sample]
    f = [p[2] for p in sample]
    n = len(sample)
    cb = sum(float(r["cost_usd"]) for r in b) / n
    cf = sum(float(r["cost_usd"]) for r in f) / n
    ub = sum(int(r["input_tokens"]) - int(r["cached_tokens"]) for r in b)
    uf = sum(int(r["input_tokens"]) - int(r["cached_tokens"]) for r in f)
    ib = sum(int(r["input_tokens"]) for r in b)
    if_ = sum(int(r["input_tokens"]) for r in f)
    sb = sum(int(r["cached_tokens"]) for r in b) / ib
    sf = sum(int(r["cached_tokens"]) for r in f) / if_
    return {
        "baseline_cost_per_session_usd": cb,
        "fixed_cost_per_session_usd": cf,
        "cost_delta_usd": cf - cb,
        "cost_delta_pct": 100 * (cf - cb) / cb,
        "uncached_delta_pct": 100 * (uf - ub) / ub,
        "cached_share_baseline_pct": 100 * sb,
        "cached_share_fixed_pct": 100 * sf,
        "cached_share_diff_pp": 100 * (sf - sb),
    }


def pct(vals, q):
    vals = sorted(vals)
    pos = (len(vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(vals) - 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=DEFAULT)
    ap.add_argument("--resamples", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    pairs = load_pairs(a.csv)
    point = stats(pairs)
    rng = random.Random(a.seed)
    boots = [stats([pairs[rng.randrange(len(pairs))] for _ in pairs]) for _ in range(a.resamples)]
    keys = ["cost_delta_usd", "cost_delta_pct", "uncached_delta_pct", "cached_share_diff_pp"]
    out = {"pairs": [p[0] for p in pairs], "n_pairs": len(pairs), "resamples": a.resamples, "seed": a.seed,
           "point": point, "ci95": {k: [pct([b[k] for b in boots], 0.025), pct([b[k] for b in boots], 0.975)] for k in keys},
           "paired_cost_deltas_usd": [float(p[2]["cost_usd"]) - float(p[1]["cost_usd"]) for p in pairs]}
    if a.json:
        print(json.dumps(out, indent=1))
        return
    print(f"pairs (session_idx): {out['pairs']}  n={len(pairs)}  resamples={a.resamples}  seed={a.seed}")
    print(f"cost per session: baseline {point['baseline_cost_per_session_usd']:.5f}  fixed {point['fixed_cost_per_session_usd']:.5f}")
    print(f"cached share: baseline {point['cached_share_baseline_pct']:.2f}%  fixed {point['cached_share_fixed_pct']:.2f}%")
    for k in keys:
        lo, hi = out["ci95"][k]
        print(f"{k}: {point[k]:.5f}  95% CI [{lo:.5f}, {hi:.5f}]")
    print("per-pair cost delta (fixed - baseline):", ", ".join(f"{d:+.5f}" for d in out["paired_cost_deltas_usd"]))


if __name__ == "__main__":
    main()
