"""MFEA reference gate (Python).

A pure function: the same request and registry snapshot always give the same
decision. Checks run in the fixed order of SPEC.md section 4; the first failure
is the primary reason, and every failure is listed. No I/O happens here.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

READABLE = {"Certified", "Expiring"}
LEVEL = {"Public": 0, "Internal": 1, "Confidential": 2, "Restricted": 3}

# Fixed check order (SPEC 4.2). Index = precedence.
ORDER = [
    "GATE_UNAVAILABLE",
    "CONTEXT_UNVERIFIED",
    "AGENT_NOT_CERTIFIED",
    "UNKNOWN_ASSET",
    "LEGAL_HOLD",
    "NOT_READABLE_STATE",
    "OUT_OF_VALIDITY",
    "PURPOSE_NOT_ALLOWED",
    "AGENT_NOT_ALLOWED",
    "USER_NOT_ALLOWED",
    "CLEARANCE_INSUFFICIENT",
    "STALE_FOR_PURPOSE",
    "CONCEPT_CONTESTED",
    # v0.2 extension (SPEC section 12): new checks are appended, never inserted, so every
    # v0.1 decision keeps its outcome and primary reason.
    "EVIDENCE_TYPE_NOT_ALLOWED",
]
SPEC_VERSION = "0.2"
EVIDENCE_TYPES = ("observed", "declared", "inferred", "simulated", "synthetic")


@dataclass
class Decision:
    asset_id: str
    outcome: str                      # ALLOW | DENY
    primary_reason: str               # NONE when allowed
    all_failed_checks: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    state: str | None = None
    resource_version: str | None = None
    owner: str | None = None
    successor: str | None = None
    epoch: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def effective_state(asset: dict, registry: dict, now: str, depth: int = 0) -> str:
    """State after expiry and lineage. Derived items take the worst state of their sources."""
    state = asset.get("state", "Uncertified")
    exp = asset.get("certification_expires")
    if state in READABLE and exp and exp < now:
        state = "Uncertified"          # lapse returns to Uncertified, never Blocked
    if depth < 5:
        for src_id in asset.get("derived_from", []):
            src = registry.get("assets", {}).get(src_id)
            src_state = "Uncertified" if src is None else effective_state(src, registry, now, depth + 1)
            if src_state not in READABLE:
                return src_state if state in READABLE else state
    return state


def _context_ok(ctx: dict, registry: dict, now_epoch: int) -> bool:
    claims = ctx.get("claims")
    if not claims:
        return False
    trusted = set(registry.get("trusted_issuers", []))
    return (
        claims.get("iss") in trusted
        and claims.get("aud") == registry.get("gate_id")
        and int(claims.get("exp", 0)) > now_epoch
        and bool(claims.get("signature_valid"))
    )


def decide_read(request: dict, registry: dict | None) -> list[Decision]:
    """Evaluate a read request for one or more assets."""
    targets = request.get("assets", [])
    if registry is None:
        return [Decision(a, "DENY", "GATE_UNAVAILABLE", ["GATE_UNAVAILABLE"]) for a in targets]

    now = request["now"]                       # ISO date, UTC
    now_epoch = int(request.get("now_epoch", 0))
    purpose_id = request["purpose"]
    ctx = request.get("context", {})
    claims = ctx.get("claims") or {}
    agent = registry.get("agents", {}).get(request.get("agent"), {})
    user = registry.get("users", {}).get(claims.get("sub"), {})
    purpose = registry.get("purposes", {}).get(purpose_id, {})
    concepts = registry.get("concepts", {})

    common: list[str] = []
    if not _context_ok(ctx, registry, now_epoch):
        common.append("CONTEXT_UNVERIFIED")
    agent_state = agent.get("state", "Uncertified")
    if agent.get("certification_expires") and agent["certification_expires"] < now and agent_state in READABLE:
        agent_state = "Uncertified"
    # R-12.3 self-modification: an agent whose running definition (prompt, tools, model, memory
    # schema) differs from the certified one is Uncertified until re-certified.
    cert_hash = agent.get("certified_definition_hash")
    if cert_hash and request.get("agent_definition_hash") != cert_hash:
        agent_state = "Uncertified"
    if agent_state not in READABLE:
        common.append("AGENT_NOT_CERTIFIED")

    out: list[Decision] = []
    for asset_id in targets:
        fails = list(common)
        warnings: list[str] = []
        asset = registry.get("assets", {}).get(asset_id)
        if asset is None:
            fails.append("UNKNOWN_ASSET")
            out.append(_finish(asset_id, fails, warnings, None, registry))
            continue
        if asset.get("legal_hold"):
            fails.append("LEGAL_HOLD")
        state = effective_state(asset, registry, now)
        vf, vt = asset.get("valid_from"), asset.get("valid_to")
        as_of = request.get("as_of", now)
        # SPEC R-4.4b (finding F-02): a Superseded version stays the authority for the period it
        # governed. An explicit as-of question inside [valid_from, valid_to] may read it.
        historical = (state == "Superseded" and "as_of" in request and vf and vt and vf <= as_of <= vt)
        if state not in READABLE and not historical:
            fails.append("NOT_READABLE_STATE")
        elif historical:
            warnings.append("HISTORICAL_VERSION")
        elif state == "Expiring":
            warnings.append("EXPIRING_SOON")
        if (vf and as_of < vf) or (vt and as_of > vt):
            fails.append("OUT_OF_VALIDITY")
        juris = asset.get("jurisdictions")
        subj = ctx.get("subject_jurisdiction")
        if purpose_id not in asset.get("purposes", []) or purpose_id not in agent.get("purposes", []) \
                or (juris and subj and subj not in juris):
            fails.append("PURPOSE_NOT_ALLOWED")
        roles = asset.get("allowed_agent_roles")
        if roles and agent.get("role") not in roles:
            fails.append("AGENT_NOT_ALLOWED")
        uroles = asset.get("allowed_user_roles")
        cls = LEVEL[asset.get("classification", "Restricted")]
        user_level = LEVEL.get(user.get("clearance", "Public"), 0)
        agent_level = LEVEL.get(agent.get("clearance", "Public"), 0)
        if (uroles and user.get("role") not in uroles) or cls > user_level:
            fails.append("USER_NOT_ALLOWED")
        if cls > agent_level:
            fails.append("CLEARANCE_INSUFFICIENT")
        fresh = asset.get("freshness", "Fresh")
        if fresh == "Stale" and purpose.get("time_sensitive"):
            fails.append("STALE_FOR_PURPOSE")
        elif fresh in ("Aging", "Stale"):
            warnings.append("FRESHNESS_" + fresh.upper())
        concept = concepts.get(asset.get("concept"), {})
        if concept.get("contested"):
            if purpose.get("merges_definitions") or purpose.get("high_risk"):
                fails.append("CONCEPT_CONTESTED")
            else:
                warnings.append("CONTESTED")
        # R-12.2 evidence type: simulated, synthetic or inferred content never stands in for
        # observed fact where the purpose says so.
        allowed_ev = purpose.get("allowed_evidence")
        if allowed_ev and asset.get("evidence_type", "observed") not in allowed_ev:
            fails.append("EVIDENCE_TYPE_NOT_ALLOWED")
        out.append(_finish(asset_id, fails, warnings, asset, registry, state))
    return out


def _finish(asset_id, fails, warnings, asset, registry, state=None) -> Decision:
    fails = sorted(set(fails), key=ORDER.index)
    successor = None
    if asset and asset.get("superseded_by"):
        succ = registry.get("assets", {}).get(asset["superseded_by"])
        if succ and succ.get("state") in READABLE and not succ.get("legal_hold"):
            successor = asset["superseded_by"]
    return Decision(
        asset_id=asset_id,
        outcome="DENY" if fails else "ALLOW",
        primary_reason=fails[0] if fails else "NONE",
        all_failed_checks=fails,
        warnings=[] if fails else warnings,
        state=state,
        resource_version=(asset or {}).get("version"),
        owner=(asset or {}).get("owner"),
        successor=successor,
        epoch=registry.get("epoch"),
    )


# ---- Other contracts (SPEC 4.5 to 4.8) ----

def verify_at_enforcement(decision: dict, current_asset: dict, current_epoch: int) -> str:
    """Enforcement point check: content is served only for the version and epoch decided."""
    if decision["outcome"] != "ALLOW":
        return "DENY"
    if decision.get("resource_version") != current_asset.get("version"):
        return "DENY:STALE_DECISION"
    if decision.get("epoch") != current_epoch:
        return "DENY:STALE_DECISION"
    return "ALLOW"


def check_grant(parent: dict, child: dict) -> str:
    """Delegation only narrows: child scope must be a subset of the parent's."""
    for key in ("assets", "purposes", "actions"):
        if not set(child.get(key, [])) <= set(parent.get(key, [])):
            return "GRANT_INVALID"
    if child.get("expires", "") > parent.get("expires", ""):
        return "GRANT_INVALID"
    return "OK"


def check_action(agent: dict, action_id: str, actions: dict, params: dict | None = None) -> str:
    """Governed action: declared, preconditions checked, autonomy tier respected."""
    action = actions.get(action_id)
    if action is None:
        return "ACTION_NOT_DECLARED"
    if action_id not in agent.get("actions", []):
        return "ACTION_NOT_ALLOWED"
    tiers = {"suggest": 0, "confirm": 1, "act": 2}
    limit = action.get("auto_limit")
    if params and limit is not None and params.get("amount", 0) > limit:
        return "NEEDS_CONFIRMATION"
    if tiers[agent.get("autonomy_tier", "suggest")] < tiers[action.get("requires_tier", "act")]:
        return "NEEDS_CONFIRMATION"
    if not params or not params.get("idempotency_key"):
        return "IDEMPOTENCY_KEY_MISSING"
    return "ALLOW"


def check_model_release(model: dict, registry: dict) -> str:
    """A model is an Asset of type model. Its training sources must permit the purpose
    'training', be readable when trained, and its classification must be at least the
    highest classification among them (classification only rises)."""
    assets = registry.get("assets", {})
    top = 0
    for src_id in model.get("trained_on", []):
        src = assets.get(src_id)
        if src is None or "training" not in src.get("purposes", []):
            return "MODEL_LINEAGE_VIOLATION"
        top = max(top, LEVEL[src.get("classification", "Restricted")])
    if LEVEL[model.get("classification", "Public")] < top:
        return "MODEL_LINEAGE_VIOLATION"
    if not model.get("evaluation", {}).get("passed"):
        return "MODEL_NOT_EVALUATED"
    return "OK"


def check_offline_bundle(bundle: dict, now_epoch: int) -> str:
    """Edge sites use a signed, expiring policy bundle; an expired bundle fails closed."""
    if not bundle.get("signature_valid"):
        return "GATE_UNAVAILABLE"
    if now_epoch > int(bundle.get("expires_epoch", 0)):
        return "GATE_UNAVAILABLE"
    return "OK"


# ---- v0.2 extensions (SPEC section 12) ----

def check_lease(decision: dict, now_epoch: int, current_asset: dict, current_epoch: int) -> str:
    """R-12.1 content lease: content held in context is a lease, not a gift. Before acting on
    held content the runtime re-checks; an expired lease or a changed version/epoch refuses."""
    if decision.get("outcome") != "ALLOW":
        return "DENY"
    if now_epoch > int(decision.get("lease_expires_epoch", 0)):
        return "DENY:LEASE_EXPIRED"
    return verify_at_enforcement(decision, current_asset, current_epoch)


def check_delegation_chain(chain: list[dict], max_depth: int = 3) -> str:
    """R-12.4 delegation chain: every hop narrows (check_grant), and depth is bounded.
    chain[0] is the human-granted root; each later grant is a spawned or delegated agent."""
    if len(chain) - 1 > max_depth:
        return "DELEGATION_TOO_DEEP"
    for parent, child in zip(chain, chain[1:]):
        if check_grant(parent, child) != "OK":
            return "GRANT_INVALID"
    return "OK"
