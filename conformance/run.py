"""Run every conformance case against the Python reference gate and the Rego policy.

Usage:  python conformance/run.py [--opa PATH] [--json reports/conformance.json]

Read cases (no `type`) are checked on both implementations: outcome, primary reason
and the full ordered list of failed checks must match the expectation and each other.
Other cases (enforce, grant, action, model, offline) test contracts that only the
Python gate implements in kit v0.1.
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mfea import gate  # noqa: E402


def merge(base, patch):
    if not isinstance(base, dict) or not isinstance(patch, dict):
        return copy.deepcopy(patch)
    out = copy.deepcopy(base)
    for k, v in patch.items():
        out[k] = merge(out.get(k), v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def opa_decide(opa: str, request: dict, registry: dict | None) -> list[dict]:
    inp = json.dumps({"request": request, "registry": registry})
    res = subprocess.run(
        [opa, "eval", "-f", "json", "-d", str(ROOT / "policy" / "mfea.rego"), "-I", "data.mfea.decisions"],
        input=inp, capture_output=True, text=True, check=True)
    return json.loads(res.stdout)["result"][0]["expressions"][0]["value"]


def run(opa: str | None):
    spec = yaml.safe_load((ROOT / "conformance" / "cases.yaml").read_text())
    rows, ok_all = [], True
    for case in spec["cases"]:
        reg = None if case.get("registry_null") else merge(spec["base_registry"], case.get("registry", {}))
        ctype = case.get("type", "read")
        row = {"id": case["id"], "title": case["title"], "type": ctype, "since": case.get("since", "0.1")}
        if ctype == "read":
            req = merge(spec["base_request"], case.get("request", {}))
            py = {d.asset_id: asdict(d) for d in gate.decide_read(req, reg)}
            op = {d["asset_id"]: d for d in opa_decide(opa, req, reg)} if opa else {}
            problems = []
            for aid, exp in case["expect"].items():
                got = py[aid]
                for key, val in exp.items():
                    if got.get(key) != val:
                        problems.append(f"python {aid}.{key}={got.get(key)!r} expected {val!r}")
                if opa:
                    o = op[aid]
                    for key in ("outcome", "primary_reason", "all_failed_checks"):
                        if o[key] != got[key]:
                            problems.append(f"rego {aid}.{key}={o[key]!r} python={got[key]!r}")
            row["python"] = {a: (py[a]["outcome"], py[a]["primary_reason"]) for a in case["expect"]}
            row["rego"] = {a: (op[a]["outcome"], op[a]["primary_reason"]) for a in case["expect"]} if opa else "not run"
        else:
            if ctype == "enforce":
                got = gate.verify_at_enforcement(case["decision"], case["current_asset"], case["current_epoch"])
            elif ctype == "grant":
                got = gate.check_grant(case["parent"], case["child"])
            elif ctype == "action":
                got = gate.check_action(reg["agents"]["hr-assistant"], case["action"], reg["actions"], case.get("params"),
                                        case.get("relied_on"), reg, spec["base_request"]["now"])
            elif ctype == "model":
                got = gate.check_model_release(case["model"], reg)
            elif ctype == "lease":
                got = gate.check_lease(case["decision"], spec["base_request"]["now_epoch"], case["current_asset"], case["current_epoch"])
            elif ctype == "chain":
                got = gate.check_delegation_chain(case["chain"], case.get("max_depth", 3))
            elif ctype == "offline":
                got = gate.check_offline_bundle(case["bundle"], spec["base_request"]["now_epoch"])
            problems = [] if got == case["expect"] else [f"python={got!r} expected {case['expect']!r}"]
            row["python"], row["rego"] = got, "n/a (Python-only contract in v0.1)"
        row["pass"] = not problems
        row["problems"] = problems
        ok_all &= row["pass"]
        rows.append(row)
    return rows, ok_all


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--opa", default=shutil.which("opa") or "/tmp/opa")
    ap.add_argument("--json")
    a = ap.parse_args()
    opa = a.opa if a.opa and Path(a.opa).exists() else None
    rows, ok = run(opa)
    for r in rows:
        print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['id']:7} {r['title']}")
        for p in r["problems"]:
            print("        ", p)
    n_read = sum(r["type"] == "read" for r in rows)
    v01 = [r for r in rows if r["since"] == "0.1"]
    print(f"Backward compatibility: {sum(r['pass'] for r in v01)}/{len(v01)} v0.1 cases pass unchanged on the v{gate.SPEC_VERSION} gate.")
    print(f"\n{sum(r['pass'] for r in rows)}/{len(rows)} cases pass; "
          f"{n_read} read cases checked on Python{' and Rego' if opa else ' only (OPA not found)'}.")
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"opa": bool(opa), "rows": rows}, indent=2))
    sys.exit(0 if ok else 1)
