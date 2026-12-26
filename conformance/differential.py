"""Differential test: the Python gate and the JavaScript gate (demo/gate.js) on random requests.

Generates N random registries and requests around the conformance fixtures, decides each with
both implementations, and counts any field that differs. Needs Node.js on PATH.
Usage: python conformance/differential.py [--n 5000] [--seed 2026]
"""
import argparse, copy, json, random, subprocess, sys, tempfile
from dataclasses import asdict
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mfea import gate  # noqa: E402

FIELDS = ["outcome", "primary_reason", "all_failed_checks", "warnings", "state", "successor", "as_of", "as_of_source"]
JS = """const M=require(process.argv[2]),F=require(process.argv[3]);let diff=0,n=0;const r={};
for(const f of F){M.decideRead(f.req,f.reg).forEach((d,i)=>{n++;r[d.primary_reason]=(r[d.primary_reason]||0)+1;
for(const k of %s)if(JSON.stringify(d[k]??null)!==JSON.stringify(f.py[i][k]??null))diff++;})}
console.log(JSON.stringify({decisions:n,mismatches:diff,reasons:r}));""" % json.dumps(FIELDS)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=5000); ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--json"); a = ap.parse_args()
    s = yaml.safe_load((ROOT / "conformance" / "cases.yaml").read_text()); rng = random.Random(a.seed)
    reg0 = s["base_registry"]; assets = list(reg0["assets"]) + ["ghost"]; purposes = list(reg0["purposes"]) + ["training"]
    states = ["Uncertified", "Certified", "Expiring", "Superseded", "Blocked"]; cls = ["Public", "Internal", "Confidential", "Restricted"]
    out = []
    for _ in range(a.n):
        reg = copy.deepcopy(reg0)
        for x in reg["assets"].values():
            if rng.random() < .3: x["state"] = rng.choice(states)
            if rng.random() < .2: x["classification"] = rng.choice(cls)
            if rng.random() < .15: x["freshness"] = rng.choice(["Fresh", "Aging", "Stale"])
            if rng.random() < .1: x["evidence_type"] = rng.choice(["observed", "simulated", "synthetic"])
            if rng.random() < .1: x["legal_hold"] = True
            # v0.2.1: random lineage and source-level controls, so inheritance is exercised
            if rng.random() < .25: x["derived_from"] = rng.sample(assets, rng.choice([1, 1, 2]))
            if rng.random() < .08: x["jurisdictions"] = rng.sample(["IN", "EU", "US"], rng.choice([1, 2]))
            if rng.random() < .06: x["allowed_agent_roles"] = rng.sample(["assistant", "finance-bot"], 1)
            if rng.random() < .06: x["allowed_user_roles"] = rng.sample(["employee", "hr_head"], 1)
            if rng.random() < .08: x["official_for"], x["scope"] = "refund_policy", rng.choice(["IN", "EU"])
            if rng.random() < .06: x["valid_from"], x["valid_to"] = rng.choice([("2025-04-01", "2026-03-31"), ("2026-04-01", "2027-03-31")])
        ag = reg["agents"]["hr-assistant"]
        if rng.random() < .2: ag["clearance"] = rng.choice(cls)
        if rng.random() < .1: ag["certification_expires"] = rng.choice(["2026-12-01", "2027-06-30"])
        if rng.random() < .1: ag["certified_definition_hash"] = "h1"
        for p in reg["purposes"].values():
            if rng.random() < .15: p["allowed_evidence"] = rng.sample(["observed", "declared", "simulated", "synthetic"], 2)
            if rng.random() < .15: p["time_sensitive"] = rng.random() < .5
        req = copy.deepcopy(s["base_request"]); req["purpose"] = rng.choice(purposes); req["assets"] = rng.sample(assets, 3)
        if rng.random() < .2: req.setdefault("context", {})["subject_jurisdiction"] = rng.choice(["IN", "EU"])
        if rng.random() < .3: req["as_of_source"] = rng.choice(["record", "user", "model"])
        if rng.random() < .3: req["as_of"] = rng.choice(["2024-10-01", "2026-01-15", "2026-12-22"])
        if rng.random() < .1: req["agent_definition_hash"] = rng.choice(["h1", "h2"])
        c = req["context"]["claims"]; r = rng.random()
        if r < .05: req["context"]["claims"] = None
        elif r < .1: c["iss"] = "bad"
        elif r < .15: c["exp"] = 1
        if req["context"]["claims"] is not None and rng.random() < .3: c["sub"] = rng.choice(["u-internal", "u-restricted", "nobody"])
        regx = None if rng.random() < .02 else reg
        out.append({"req": req, "reg": regx, "py": [asdict(d) for d in gate.decide_read(req, regx)]})
    with tempfile.TemporaryDirectory() as td:
        fz = Path(td) / "fuzz.json"; fz.write_text(json.dumps(out)); js = Path(td) / "run.js"; js.write_text(JS)
        res = json.loads(subprocess.run(["node", str(js), str(ROOT / "demo" / "gate.js"), str(fz)], capture_output=True, text=True, check=True).stdout)
    print(f"{res['decisions']} decisions, {res['mismatches']} mismatched fields, {len(res['reasons'])} distinct primary reasons exercised")
    if a.json: Path(a.json).write_text(json.dumps(res, indent=2))
    sys.exit(0 if res["mismatches"] == 0 else 1)


if __name__ == "__main__":
    main()
