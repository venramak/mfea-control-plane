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
from mfea import store as store_mod  # noqa: E402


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


def run_store_case(spec, case, reg):
    """F-08 and replay: decide, change metadata through the reference store, then check the cached
    decision, a fresh decision and (for replay) a decision replayed at the original epoch."""
    st = store_mod.MetadataStore(reg, gate)
    req = merge(spec["base_request"], case.get("request", {}))
    req["assets"] = [case["asset"]]
    d0 = asdict(st.decide(req)[0])
    for step in case["steps"]:
        st.update(step.get("kind", "assets"), step["key"], step["set"])
    got = {"epoch_moved": st.epoch != d0["epoch"],
           "cached": gate.verify_at_enforcement(d0, st.registry["assets"].get(case["asset"], {}), st.epoch),
           "fresh": st.decide(req)[0].primary_reason}
    if case["type"] == "replay":
        got["replay"] = st.replay(d0, req).primary_reason
    return {k: got[k] for k in case["expect"]}


def run_reuse_case(spec, case, reg):
    """F-09: reuse of held content in an answer, an action or a handoff. The decision is made on the
    base registry; the case's registry patch is the state at the moment of reuse."""
    req = merge(spec["base_request"], case.get("request", {}))
    decision = None
    if not case.get("no_decision"):
        base = copy.deepcopy(spec["base_registry"])
        r0 = dict(req); r0["assets"] = [case["asset"]]
        decision = asdict(gate.decide_read(r0, base)[0])
        decision["lease_expires_epoch"] = case.get("lease_expires_epoch", spec["base_request"]["now_epoch"] + 3600)
    return gate.check_reuse(decision, spec["base_request"]["now_epoch"], reg["assets"].get(case["asset"]),
                            reg.get("epoch"), case.get("use", "answer"), case.get("receiver"), reg, req)


def run(opa: str | None):
    spec = yaml.safe_load((ROOT / "conformance" / "cases.yaml").read_text())
    rows, ok_all = [], True
    for case in spec["cases"]:
        try:
            row = _run_case(spec, case, opa)
        except Exception as e:  # a crash is a failed case (matters for seeded faults)
            row = {"id": case["id"], "title": case["title"], "type": case.get("type", "read"),
                   "since": case.get("since", "0.1"), "pass": False, "problems": [f"error: {e!r}"]}
        ok_all &= row["pass"]
        rows.append(row)
    return rows, ok_all


def _run_case(spec, case, opa):
    if True:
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
            elif ctype in ("store", "replay"):
                got = run_store_case(spec, case, reg)
            elif ctype == "reuse":
                got = run_reuse_case(spec, case, reg)
            problems = [] if got == case["expect"] else [f"python={got!r} expected {case['expect']!r}"]
            row["python"], row["rego"] = got, "n/a (Python-only contract in v0.1)"
        row["pass"] = not problems
        row["problems"] = problems
        return row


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
