"""Seeded-fault (mutation) test of the conformance suite.

Each mutant breaks one rule of the reference gate. A mutant is 'killed' when at least
one conformance case fails. Survivors show rules the suite does not yet test.
Usage: python conformance/mutation.py [--json reports/mutation.json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "mfea" / "gate.py").read_text()
STORE_SRC = (ROOT / "mfea" / "store.py").read_text()

MUTANTS = [
    ("M01 Expiring not readable", 'READABLE = {"Certified", "Expiring"}', 'READABLE = {"Certified"}'),
    ("M02 Lapse goes to Blocked", 'state = "Uncertified"          # lapse', 'state = "Blocked"          # lapse'),
    ("M03 Lineage ignored", "frontier = list(asset.get(\"derived_from\", []))", "frontier = []"),
    ("M04 Context check skipped", "if not _context_ok(ctx, registry, now_epoch):", "if False:"),
    ("M05 Audience not checked", 'and claims.get("aud") == registry.get("gate_id")', ''),
    ("M06 Agent expiry ignored", 'if agent.get("certification_expires") and', 'if False and'),
    ("M07 Legal hold ignored", 'if r["legal_hold"]:', 'if False:'),
    ("M08 Validity period ignored", "if (vf and as_of < vf) or (vt and as_of > vt):", "if False:"),
    ("M09 Agent purpose not checked", ' or purpose_id not in agent.get("purposes", [])', ''),
    ("M10 Jurisdiction ignored", "or (juris is not None and subj and subj not in juris)", "or False"),
    ("M11 User clearance ignored", "or cls > user_level:", "or False:"),
    ("M12 Agent clearance ignored", "if cls > agent_level:", "if False:"),
    ("M13 Staleness ignored", 'if fresh == "Stale" and purpose.get("time_sensitive"):', 'if False:'),
    ("M14 Contested never refused", 'if purpose.get("merges_definitions") or purpose.get("high_risk"):', 'if False:'),
    ("M15 Precedence reversed", "fails = sorted(set(fails), key=ORDER.index)", "fails = sorted(set(fails), key=ORDER.index, reverse=True)"),
    ("M16 Fail-open when store down", 'return [Decision(a, "DENY", "GATE_UNAVAILABLE", ["GATE_UNAVAILABLE"]) for a in targets]',
     'return [Decision(a, "ALLOW", "NONE", []) for a in targets]'),
    ("M17 Successor not checked", 'if succ and succ.get("state") in READABLE and not succ.get("legal_hold"):', 'if succ:'),
    ("M18 Version fence off", 'if decision.get("resource_version") != current_asset.get("version"):', 'if False:'),
    ("M19 Epoch fence off", 'if decision.get("epoch") != current_epoch:', 'if False:'),
    ("M20 Grant may widen", 'if not set(child.get(key, [])) <= set(parent.get(key, [])):', 'if False:'),
    ("M21 Auto-limit ignored", 'if params and limit is not None and params.get("amount", 0) > limit:', 'if False:'),
    ("M22 Idempotency not required", 'if not params or not params.get("idempotency_key"):', 'if False:'),
    ("M23 Training purpose not checked", 'if src is None or "training" not in src.get("purposes", []):', 'if src is None:'),
    ("M24 Model classification may drop", 'if LEVEL[model.get("classification", "Public")] < top:', 'if False:'),
    ("M26 As-of unlocks any state", 'historical = (state == "Superseded" and', 'historical = (state != "Certified" and'),
    ("M27 As-of ignores the period", 'and vf and vt and vf <= as_of <= vt\n', 'and vf and vt\n'),
    ("M28 Self-modification ignored", 'if cert_hash and request.get("agent_definition_hash") != cert_hash:', 'if False:'),
    ("M29 Evidence type ignored", 'if allowed_ev and not r["evidence_types"] <= set(allowed_ev):', 'if False:'),
    ("M30 Lease expiry ignored", 'if now_epoch > int(decision.get("lease_expires_epoch", 0)):\n        return "DENY:LEASE_EXPIRED"\n    return verify', 'if False:\n        return "DENY:LEASE_EXPIRED"\n    return verify'),
    ("M31 Chain only checks first hop", 'for parent, child in zip(chain, chain[1:]):', 'for parent, child in zip(chain[:2], chain[1:2]):'),
    ("M32 Chain depth unbounded", 'if len(chain) - 1 > max_depth:', 'if False:'),
    ("M33 New check inserted early, not appended", '    "LEGAL_HOLD",\n    "NOT_READABLE_STATE",', '    "LEGAL_HOLD",\n    "EVIDENCE_TYPE_NOT_ALLOWED",\n    "NOT_READABLE_STATE",'),
    ("M25 Expired bundle accepted", 'if now_epoch > int(bundle.get("expires_epoch", 0)):', 'if False:'),
    # v0.2.1: findings F-04 (derived items inherit every control) and F-05 (actions re-check sources)
    ("M34 Hold not inherited", '"legal_hold": any(a.get("legal_hold") for a in chain),', '"legal_hold": bool(asset.get("legal_hold")),'),
    ("M35 Classification not inherited", '"classification_level": max(LEVEL[a.get("classification", "Restricted")] for a in chain),',
     '"classification_level": LEVEL[asset.get("classification", "Restricted")],'),
    ("M36 Purposes not narrowed by sources", "    for src in ancestors:\n        purposes &= set(src.get(\"purposes\", []))\n", ""),
    ("M37 Validity not inherited", 'vfs = [a["valid_from"] for a in chain if a.get("valid_from")]', 'vfs = [a["valid_from"] for a in [asset] if a.get("valid_from")]'),
    ("M38 Over-long lineage fails open", "return ancestors, missing, any(x not in seen for x in frontier)", "return ancestors, missing, False"),
    ("M39 Missing source fails open", "if missing or too_deep:", "if too_deep:"),
    ("M40 Jurisdictions not inherited", '"jurisdictions": narrowed("jurisdictions"),', '"jurisdictions": set(asset["jurisdictions"]) if asset.get("jurisdictions") else None,'),
    ("M41 Agent roles not inherited", '"allowed_agent_roles": narrowed("allowed_agent_roles"),', '"allowed_agent_roles": None,'),
    ("M42 User roles not inherited", '"allowed_user_roles": narrowed("allowed_user_roles"),', '"allowed_user_roles": None,'),
    ("M43 Freshness not inherited", '"freshness": max((a.get("freshness", "Fresh") for a in chain), key=FRESH_RANK.__getitem__),',
     '"freshness": asset.get("freshness", "Fresh"),'),
    ("M44 Evidence type not inherited", '"evidence_types": {a.get("evidence_type", "observed") for a in chain},', '"evidence_types": {asset.get("evidence_type", "observed")},'),
    ("M45 Contested concept not inherited", '"concepts": [a["concept"] for a in chain if a.get("concept")],', '"concepts": [asset["concept"]] if asset.get("concept") else [],'),
    ("M46 Action does not re-check sources", "    for d in relied_on or []:\n", "    for d in []:\n"),
    ("M47 Action ignores a source's current state", 'if effective_state(current, registry, now or "") not in READABLE:', 'if False:'),
    ("M48 Action may skip required sources", 'if action.get("requires_sources") and not relied_on:', 'if False:'),
    ("M49 Superseded can hide a worse source state", "return max(bad, key=lambda s: STATE_RANK.get(s, 4))", "return min(bad, key=lambda s: STATE_RANK.get(s, 4))"),
    # v0.2.2: F-08 (store), F-09 (reuse and handoff), F-10 (official source), O-02 (date source), replay
    ("M50 Official-source conflict ignored", "if official_conflict(asset_id, asset, registry, now):", "if False:"),
    ("M51 Declared official source not honoured", "return declared != asset_id", "return True"),
    ("M52 Contested flag does not take over", 'if c.get("contested"):\n        return False\n    claimants', 'claimants'),
    ("M53 Superseded claimant still counts", "and _own_state(a, now) in READABLE)", ")"),
    ("M54 Model-inferred date unlocks old version", 'and request.get("as_of_source") != "model")', ")"),
    ("M55 Reuse ignores the lease", 'return "DENY:LEASE_EXPIRED"\n    if current_asset is None:', 'pass\n    if current_asset is None:'),
    ("M56 Handoff inherits the sender's access", 'if use == "handoff":', "if False:"),
    ("M57 Content handed on without a decision", 'return "DENY:NO_DECISION"', 'return "ALLOW"'),
    ("M58 Reuse ignores a changed epoch", "    v = verify_at_enforcement(decision, current_asset, current_epoch)\n    if v != \"ALLOW\":\n        return v\n", ""),
    ("M59 Store: governance change does not move the epoch", "if record.get(field) != value and field not in DESCRIPTIVE_FIELDS:", "if False:", "store"),
    ("M60 Store: descriptive edit moves the epoch", "if record.get(field) != value and field not in DESCRIPTIVE_FIELDS:", "if record.get(field) != value:", "store"),
    ("M61 Store: replay uses today's metadata", 'snapshot = self.history.get(decision.get("epoch"))', "snapshot = self.registry", "store"),
]


def load(src: str, name: str = "mfea.gate") -> types.ModuleType:
    mod = types.ModuleType(name)
    exec(compile(src, "gate_mutant.py", "exec"), mod.__dict__)
    return mod


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--json"); a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "conformance"))
    import run as runner  # noqa: E402
    results = []
    real_gate, real_store = runner.gate, runner.store_mod
    for name, old, new, *target in MUTANTS:
        on_store = target == ["store"]
        src = STORE_SRC if on_store else SRC
        assert src.count(old) == 1, f"{name}: anchor not unique or missing"
        runner.gate = real_gate if on_store else load(src.replace(old, new))
        runner.store_mod = load(src.replace(old, new), "mfea.store") if on_store else real_store
        rows, ok = runner.run(opa=None)
        killers = [r["id"] for r in rows if not r["pass"]]
        results.append({"mutant": name, "killed": not ok, "killed_by": killers})
        print(f"{'KILLED ' if not ok else 'SURVIVED'} {name:38} {', '.join(killers[:6])}")
    k = sum(r["killed"] for r in results)
    print(f"\n{k}/{len(results)} mutants killed ({100 * k / len(results):.0f}%).")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
