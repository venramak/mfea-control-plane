"""Shadow-mode report: the primary H1 measure and its uncertainty.

Input: a decision log (JSONL), one line per agent read, with at least
  asset_id, outcome (what the gate WOULD decide), primary_reason, reviewed (bool: the asset
  has an owner and a policy record), native_allowed (bool: what the platform's own RBAC/labels allowed).
Outputs:
  violation gap  = share of READS OF REVIEWED ASSETS the gate would refuse        (H1 primary)
  coverage gap   = share of all reads that touched unreviewed assets               (reported apart)
  incremental gap= share of reads native controls ALLOWED that the gate refuses    (H1 vs baseline)
with Wilson 95% intervals (reads treated as independent) and a cluster bootstrap by asset
(reads of one asset are correlated; this interval is the one to quote).

Usage: python harness/shadow_report.py LOG.jsonl [--seed 7] [--boot 2000] [--json out.json]
"""
from __future__ import annotations

import argparse, json, math, random
from collections import defaultdict
from pathlib import Path


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def cluster_boot(rows, pred, denom, boot: int, seed: int):
    """Resample assets with replacement; ratio of sums over the resampled clusters."""
    by = defaultdict(list)
    for r in rows:
        by[r["asset_id"]].append(r)
    keys = list(by)
    rng = random.Random(seed)
    stats = []
    for _ in range(boot):
        num = den = 0
        for _ in keys:
            for r in by[rng.choice(keys)]:
                if denom(r):
                    den += 1
                    num += pred(r)
        if den:
            stats.append(num / den)
    stats.sort()
    lo, hi = stats[int(0.025 * len(stats))], stats[int(0.975 * len(stats)) - 1]
    return lo, hi, len(keys)


def report(rows, boot=2000, seed=7):
    out = {}
    measures = {
        "violation_gap": (lambda r: r["reviewed"], lambda r: r["outcome"] == "DENY"),
        "coverage_gap": (lambda r: True, lambda r: not r["reviewed"]),
        "incremental_gap": (lambda r: r["reviewed"] and r.get("native_allowed", True), lambda r: r["outcome"] == "DENY"),
    }
    for name, (den, pred) in measures.items():
        sub = [r for r in rows if den(r)]
        k = sum(pred(r) for r in sub)
        p, wl, wh = wilson(k, len(sub))
        bl, bh, clusters = cluster_boot(rows, pred, den, boot, seed)
        out[name] = {"k": k, "n": len(sub), "estimate": round(p, 4), "wilson95": [round(wl, 4), round(wh, 4)],
                     "cluster_boot95": [round(bl, 4), round(bh, 4)], "clusters": clusters}
    reasons = defaultdict(int)
    for r in rows:
        if r["reviewed"] and r["outcome"] == "DENY":
            reasons[r["primary_reason"]] += 1
    out["refusals_by_primary_reason"] = dict(sorted(reasons.items(), key=lambda x: -x[1]))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("log"); ap.add_argument("--boot", type=int, default=2000); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--json")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.log).read_text().splitlines() if l.strip()]
    res = report(rows, a.boot, a.seed)
    res["source"] = a.log
    res["synthetic"] = any(r.get("synthetic") for r in rows)
    print(json.dumps(res, indent=2))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=2))
