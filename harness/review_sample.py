"""Draw the blind consequential-review sample (H1 validity check, H2).

Picks reads the gate would refuse, stratified by primary reason and capped per asset, strips
the gate's verdict and reason, and writes two files:
  sample_blind.csv  for reviewers: read_id, asset, purpose, answer text, and the rubric columns
  sample_key.csv    kept by the analyst: read_id with the gate's outcome and reason
Reviewers score each read with protocol/consequential_rubric.md. A pre-registered rule
(protocol/analysis_plan.md, A3) says: if fewer than 20% of sampled refusals are judged
consequential, that counts AGAINST the model.

Usage: python harness/review_sample.py LOG.jsonl --n 100 --per-asset 3 --seed 5 --outdir reports/
"""
import argparse, csv, json, random
from collections import defaultdict
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log"); ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--per-asset", type=int, default=3); ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--outdir", default="reports")
    a = ap.parse_args()
    rows = [json.loads(l) for l in Path(a.log).read_text().splitlines() if l.strip()]
    denies = [r for r in rows if r.get("reviewed") and r["outcome"] == "DENY"]
    rng = random.Random(a.seed)
    rng.shuffle(denies)
    by_reason = defaultdict(list)
    for r in denies:
        by_reason[r["primary_reason"]].append(r)
    picked, per_asset = [], defaultdict(int)
    while len(picked) < a.n and any(by_reason.values()):
        for reason in sorted(by_reason):
            while by_reason[reason]:
                r = by_reason[reason].pop()
                if per_asset[r["asset_id"]] < a.per_asset:
                    per_asset[r["asset_id"]] += 1
                    picked.append(r)
                    break
            if len(picked) >= a.n:
                break
    rng.shuffle(picked)
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    cols = ["read_id", "asset_id", "purpose", "answer_text", "consequential_0_3", "harm_type",
            "right_source_yes_no_unsure", "if_right_likely_cause", "reviewer", "notes"]
    with open(out / "sample_blind.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader()
        for r in picked:
            w.writerow({"read_id": r["read_id"], "asset_id": r["asset_id"], "purpose": r.get("purpose", ""),
                        "answer_text": r.get("answer_text", "")})
    with open(out / "sample_key.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["read_id", "outcome", "primary_reason"])
        for r in picked:
            w.writerow([r["read_id"], r["outcome"], r["primary_reason"]])
    print(f"{len(picked)} reads sampled from {len(denies)} refusals across {len(per_asset)} assets.")


if __name__ == "__main__":
    main()
