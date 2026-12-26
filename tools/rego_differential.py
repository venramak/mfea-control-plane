"""Rego vs Python on random lineage-heavy requests (slow: one OPA call per request).

Not part of `make check`; run it after changing either implementation.
Usage: python tools/rego_differential.py [--n 300] [--seed 7] [--opa /path/to/opa]
"""
import argparse, copy, json, random, shutil, subprocess, sys
from dataclasses import asdict
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mfea import gate  # noqa: E402


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=300); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--opa", default=shutil.which("opa") or "/tmp/opa"); ap.add_argument("--json"); a = ap.parse_args()
    s = yaml.safe_load((ROOT / "conformance" / "cases.yaml").read_text()); rng = random.Random(a.seed)
    reg0 = s["base_registry"]; assets = list(reg0["assets"]) + ["ghost"]
    n = mism = errors = 0
    for _ in range(a.n):
        reg = copy.deepcopy(reg0)
        for x in reg["assets"].values():
            if rng.random() < .3: x["derived_from"] = rng.sample(assets, rng.choice([1, 2]))
            if rng.random() < .1: x["legal_hold"] = True
            if rng.random() < .15: x["classification"] = rng.choice(["Public", "Internal", "Confidential", "Restricted"])
            if rng.random() < .1: x["jurisdictions"] = rng.sample(["IN", "EU"], 1)
            if rng.random() < .1: x["state"] = rng.choice(["Uncertified", "Certified", "Superseded", "Blocked"])
            if rng.random() < .05: x["freshness"] = "Stale"
            if rng.random() < .1: x["official_for"], x["scope"] = "refund_policy", rng.choice(["IN", "EU"])
        req = copy.deepcopy(s["base_request"]); req["assets"] = rng.sample(assets, 4); req["purpose"] = rng.choice(list(reg0["purposes"]))
        if rng.random() < .3: req["context"]["subject_jurisdiction"] = rng.choice(["IN", "EU"])
        if rng.random() < .3: req["context"]["claims"]["sub"] = "u-internal"
        if rng.random() < .3: req["as_of_source"] = rng.choice(["record", "user", "model"])
        if rng.random() < .2: req["as_of"] = rng.choice(["2024-10-01", "2026-01-15"])
        py = [asdict(d) for d in gate.decide_read(req, reg)]
        out = subprocess.run([a.opa, "eval", "-f", "json", "-d", str(ROOT / "policy" / "mfea.rego"), "-I", "data.mfea.decisions"],
                             input=json.dumps({"request": req, "registry": reg}), capture_output=True, text=True)
        if out.returncode:
            errors += 1; continue
        rg = json.loads(out.stdout)["result"][0]["expressions"][0]["value"]
        for p, r in zip(py, rg):
            n += 1
            mism += sum(p[k] != r[k] for k in ("outcome", "primary_reason", "all_failed_checks"))
    res = {"requests": a.n, "decisions": n, "mismatched_fields": mism, "opa_errors": errors}
    print(f"Rego vs Python: {n} decisions, {mism} mismatched fields, {errors} OPA evaluation errors")
    if a.json: Path(a.json).write_text(json.dumps(res, indent=2))
    sys.exit(0 if mism == 0 and errors == 0 else 1)


if __name__ == "__main__":
    main()
