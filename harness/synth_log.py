"""SYNTHETIC decision log for testing the harness. NOT EVIDENCE.

It exists only so that the analysis code can be run end to end and its intervals checked
against a known truth before any real pilot data exist. Every line carries "synthetic": true,
and every report built from it says so. The planted true violation gap is TRUE_GAP.

Usage: python harness/synth_log.py OUT.jsonl [--assets 120] [--reads 4000] [--seed 11]
"""
import argparse, json, random

TRUE_GAP = 0.12          # planted share of reviewed-asset reads that should be refused
COVERAGE = 0.70          # share of assets with an owner and policy record
REASONS = ["NOT_READABLE_STATE", "PURPOSE_NOT_ALLOWED", "STALE_FOR_PURPOSE", "USER_NOT_ALLOWED", "CONCEPT_CONTESTED"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--assets", type=int, default=120)
    ap.add_argument("--reads", type=int, default=4000); ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    assets = []
    for i in range(a.assets):
        reviewed = rng.random() < COVERAGE
        # asset-level heterogeneity: some assets are badly governed (clustered refusals)
        p_deny = min(0.95, rng.betavariate(0.6, 0.6 / TRUE_GAP * (1 - TRUE_GAP))) if reviewed else None
        popularity = rng.paretovariate(1.3)
        assets.append((f"asset-{i:03}", reviewed, p_deny, popularity))
    weights = [x[3] for x in assets]
    with open(a.out, "w") as f:
        for n in range(a.reads):
            aid, reviewed, p_deny, _ = rng.choices(assets, weights)[0]
            deny = (rng.random() < p_deny) if reviewed else True
            native_allowed = rng.random() < (0.9 if not deny else 0.7)
            f.write(json.dumps({"synthetic": True, "read_id": n, "asset_id": aid, "reviewed": reviewed,
                                "outcome": "DENY" if deny else "ALLOW",
                                "primary_reason": rng.choice(REASONS) if deny else "NONE",
                                "native_allowed": native_allowed}) + "\n")


if __name__ == "__main__":
    main()
