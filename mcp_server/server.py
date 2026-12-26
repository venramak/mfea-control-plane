"""MFEA MCP binding (kit v0.1): four tools in front of governed knowledge.

  mfea_find     list candidate assets for a concept, with trust state (no content)
  mfea_read     gate decision for each asset; content and a context packet only on ALLOW
  mfea_explain  why a read was refused, who can fix it, and the readable successor if any
  mfea_act      governed action check (declared, tier, auto-limit, idempotency, sources re-checked)

Identity rule (SPEC R-3.2, hard case HC-09): the user and agent identity come from the
transport's verified token, never from tool arguments. In production this server is an
OAuth 2.1 resource server and publishes RFC 9728 Protected Resource Metadata (MCP
2026-07-28 authorization). In the kit, `claims_provider` stands in for token validation.

Every decision is appended to a JSONL decision log, the input to harness/shadow_report.py.
Run (stdio):  python mcp_server/server.py
"""
from __future__ import annotations

import json
import sys
import time
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Callable

import yaml
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mfea import gate  # noqa: E402


def build_server(registry: dict, content: dict[str, str], claims_provider: Callable[[], dict],
                 agent_id: str, log_path: Path, now: Callable[[], tuple[str, int]], shadow: bool = False) -> MCPServer:
    srv = MCPServer("mfea-gate")
    decisions: dict[str, dict] = {}

    def _log(rec: dict):
        with open(log_path, "a") as f:
            f.write(json.dumps(rec) + "\n")

    @srv.tool()
    def mfea_find(concept: str) -> list[dict]:
        """List assets that carry a concept, with their trust state. Returns no content."""
        today, _ = now()
        out = []
        for aid, a in registry["assets"].items():
            if a.get("concept") == concept:
                out.append({"asset_id": aid, "state": gate.effective_state(a, registry, today),
                            "version": a.get("version"), "owner": a.get("owner")})
        return out

    @srv.tool()
    def mfea_read(asset_ids: list[str], purpose: str, as_of: str | None = None,
                  as_of_source: str | None = None) -> list[dict]:
        """Ask the gate to read assets for a purpose. Content is returned only when allowed.

        as_of_source says where a past date came from: "record" (a governed field such as a claim's
        filing date), "user" (stated by the person) or "model" (inferred from the question). A
        model-inferred date never unlocks a superseded version (SPEC R-4.4c)."""
        today, epoch_s = now()
        req = {"agent": agent_id, "purpose": purpose, "assets": asset_ids, "now": today, "now_epoch": epoch_s,
               "context": {"claims": claims_provider()}}
        if as_of:
            req["as_of"] = as_of
            if as_of_source:
                req["as_of_source"] = as_of_source
        results = []
        for d in gate.decide_read(req, registry):
            rec = asdict(d) | {"decision_id": "dec-" + uuid.uuid4().hex[:12], "purpose": purpose, "agent": agent_id,
                               "user": (req["context"]["claims"] or {}).get("sub"), "ts": epoch_s,
                               "mode": "shadow" if shadow else "enforce"}
            decisions[rec["decision_id"]] = rec
            _log(rec)
            if d.outcome == "ALLOW" or shadow:
                a = registry["assets"][d.asset_id]
                c = registry.get("concepts", {}).get(a.get("concept"), {})
                rec = rec | {"context_packet": {
                    "asset_id": d.asset_id, "resource_version": d.resource_version, "concept": a.get("concept"),
                    "definition_in_scope": c.get("definition"), "state": d.state, "freshness": a.get("freshness", "Fresh"),
                    "warnings": d.warnings, "owner": d.owner, "decision_id": rec["decision_id"],
                    "content": content.get(d.asset_id, ""), "citation": f"{d.asset_id}@{d.resource_version}"}}
            results.append(rec)
        return results

    @srv.tool()
    def mfea_explain(decision_id: str) -> dict:
        """Explain a decision: every failed check, the owner who can fix it, and any readable successor."""
        d = decisions.get(decision_id)
        if not d:
            return {"error": "UNKNOWN_DECISION"}
        return {k: d[k] for k in ("decision_id", "asset_id", "outcome", "primary_reason", "all_failed_checks",
                                  "owner", "successor", "resource_version")}

    @srv.tool()
    def mfea_act(action_id: str, params: dict, based_on: list[str] | None = None) -> dict:
        """Check a governed action just before the agent takes it.

        based_on lists the decision ids of the reads the action rests on. Each source is re-checked
        now (SPEC R-6.4); an unknown decision id counts as a source that cannot be re-checked.
        """
        today, epoch_s = now()
        relied = [decisions.get(i, {"asset_id": None, "outcome": "DENY"}) for i in (based_on or [])]
        verdict = gate.check_action(registry["agents"][agent_id], action_id, registry.get("actions", {}), params,
                                    relied, registry, today)
        _log({"type": "action", "agent": agent_id, "action": action_id, "based_on": based_on or [],
              "verdict": verdict, "ts": epoch_s})
        return {"action_id": action_id, "verdict": verdict}

    return srv


def demo_registry():
    spec = yaml.safe_load((ROOT / "conformance" / "cases.yaml").read_text())
    reg = spec["base_registry"]
    reg["concepts"]["leave_policy"]["definition"] = "Rules for paid leave for all employees"
    content = {"policy-leave-v7": "Employees accrue 24 days of paid leave per year (v7).",
               "policy-leave-v6": "Employees accrue 21 days of paid leave per year (v6, superseded).",
               "chunk-v6-12": "...21 days of paid leave..."}
    claims = spec["base_request"]["context"]["claims"]
    return reg, content, lambda: dict(claims), ("2026-12-22", spec["base_request"]["now_epoch"])


if __name__ == "__main__":
    reg, content, claims, fixed = demo_registry()
    build_server(reg, content, claims, "hr-assistant", ROOT / "reports" / "mcp_decisions.jsonl", lambda: fixed).run()
