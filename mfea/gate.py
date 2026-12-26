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
    # v0.2.2 (finding F-10): appended, never inserted.
    "OFFICIAL_SOURCE_CONFLICT",
]
SPEC_VERSION = "0.2.2"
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
    as_of: str | None = None           # v0.2.2 (O-02): the date asked about, and where it came from
    as_of_source: str | None = None    # record | user | model | None (not stated)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


MAX_LINEAGE_DEPTH = 5      # SPEC R-4.2b: hops checked; a longer chain fails closed
FRESH_RANK = {"Fresh": 0, "Aging": 1, "Stale": 2}
# R-4.2: "worst" state, most severe last. Superseded is the mildest non-readable state because an
# as-of question may still read it (R-4.4b); it must never win over Uncertified or Blocked.
STATE_RANK = {"Certified": 0, "Expiring": 1, "Superseded": 2, "Uncertified": 3, "Blocked": 4}


def _own_state(asset: dict, now: str) -> str:
    state = asset.get("state", "Uncertified")
    exp = asset.get("certification_expires")
    if state in READABLE and exp and exp < now:
        return "Uncertified"
    return state


def lineage(asset: dict, registry: dict) -> tuple[list[dict], bool, bool]:
    """Sources of a derived item, breadth first, up to MAX_LINEAGE_DEPTH hops.

    Returns (ancestors, a_source_is_missing, chain_too_deep). Cycles are visited once.
    """
    assets = registry.get("assets", {})
    seen: set[str] = set()
    ancestors: list[dict] = []
    missing = False
    frontier = list(asset.get("derived_from", []))
    depth = 0
    while frontier:
        depth += 1
        if depth > MAX_LINEAGE_DEPTH:
            return ancestors, missing, any(x not in seen for x in frontier)
        nxt: list[str] = []
        for src_id in frontier:
            if src_id in seen:
                continue
            seen.add(src_id)
            src = assets.get(src_id)
            if src is None:
                missing = True
                continue
            ancestors.append(src)
            nxt.extend(src.get("derived_from", []))
        frontier = nxt
    return ancestors, missing, False


def effective_state(asset: dict, registry: dict, now: str, depth: int = 0) -> str:
    """State after expiry and lineage. Derived items take the worst state of their sources."""
    state = asset.get("state", "Uncertified")
    exp = asset.get("certification_expires")
    if state in READABLE and exp and exp < now:
        state = "Uncertified"          # lapse returns to Uncertified, never Blocked
    ancestors, missing, too_deep = lineage(asset, registry)
    states = [state] + [_own_state(src, now) for src in ancestors]
    if missing or too_deep:
        states.append("Uncertified")   # R-4.2b: broken or over-long lineage fails closed
    bad = [s for s in states if s not in READABLE]
    if not bad:
        return state
    return max(bad, key=lambda s: STATE_RANK.get(s, 4))


def effective_restrictions(asset: dict, registry: dict) -> dict:
    """SPEC R-4.2a (finding F-04): a derived item is at least as restricted as its strictest
    source on every control, not only trust state. One record, the strictest of the chain."""
    ancestors, _, _ = lineage(asset, registry)
    chain = [asset] + ancestors

    def narrowed(key: str):
        sets = [set(a[key]) for a in chain if a.get(key)]
        return set.intersection(*sets) if sets else None

    purposes = set(asset.get("purposes", []))
    for src in ancestors:
        purposes &= set(src.get("purposes", []))
    vfs = [a["valid_from"] for a in chain if a.get("valid_from")]
    vts = [a["valid_to"] for a in chain if a.get("valid_to")]
    return {
        "legal_hold": any(a.get("legal_hold") for a in chain),
        "classification_level": max(LEVEL[a.get("classification", "Restricted")] for a in chain),
        "purposes": purposes,
        "jurisdictions": narrowed("jurisdictions"),
        "allowed_agent_roles": narrowed("allowed_agent_roles"),
        "allowed_user_roles": narrowed("allowed_user_roles"),
        "valid_from": max(vfs) if vfs else None,
        "valid_to": min(vts) if vts else None,
        "freshness": max((a.get("freshness", "Fresh") for a in chain), key=FRESH_RANK.__getitem__),
        "evidence_types": {a.get("evidence_type", "observed") for a in chain},
        "concepts": [a["concept"] for a in chain if a.get("concept")],
    }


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
        r = effective_restrictions(asset, registry)
        if r["legal_hold"]:
            fails.append("LEGAL_HOLD")
        state = effective_state(asset, registry, now)
        vf, vt = r["valid_from"], r["valid_to"]
        as_of = request.get("as_of", now)
        # SPEC R-4.4b (finding F-02): a Superseded version stays the authority for the period it
        # governed. An explicit as-of question inside [valid_from, valid_to] may read it.
        # SPEC R-4.4c (O-02): a date the model inferred from the question never unlocks an old
        # version; the date must come from a governed record or the user.
        historical = (state == "Superseded" and "as_of" in request and vf and vt and vf <= as_of <= vt
                      and request.get("as_of_source") != "model")
        if state not in READABLE and not historical:
            fails.append("NOT_READABLE_STATE")
        elif historical:
            warnings.append("HISTORICAL_VERSION")
        elif state == "Expiring":
            warnings.append("EXPIRING_SOON")
        if (vf and as_of < vf) or (vt and as_of > vt):
            fails.append("OUT_OF_VALIDITY")
        juris = r["jurisdictions"]
        subj = ctx.get("subject_jurisdiction")
        if purpose_id not in r["purposes"] or purpose_id not in agent.get("purposes", []) \
                or (juris is not None and subj and subj not in juris):
            fails.append("PURPOSE_NOT_ALLOWED")
        roles = r["allowed_agent_roles"]
        if roles is not None and agent.get("role") not in roles:
            fails.append("AGENT_NOT_ALLOWED")
        uroles = r["allowed_user_roles"]
        cls = r["classification_level"]
        user_level = LEVEL.get(user.get("clearance", "Public"), 0)
        agent_level = LEVEL.get(agent.get("clearance", "Public"), 0)
        if (uroles is not None and user.get("role") not in uroles) or cls > user_level:
            fails.append("USER_NOT_ALLOWED")
        if cls > agent_level:
            fails.append("CLEARANCE_INSUFFICIENT")
        fresh = r["freshness"]
        if fresh == "Stale" and purpose.get("time_sensitive"):
            fails.append("STALE_FOR_PURPOSE")
        elif fresh in ("Aging", "Stale"):
            warnings.append("FRESHNESS_" + fresh.upper())
        if any(concepts.get(c, {}).get("contested") for c in r["concepts"]):
            if purpose.get("merges_definitions") or purpose.get("high_risk"):
                fails.append("CONCEPT_CONTESTED")
            else:
                warnings.append("CONTESTED")
        # R-12.2 evidence type: simulated, synthetic or inferred content never stands in for
        # observed fact where the purpose says so.
        allowed_ev = purpose.get("allowed_evidence")
        if allowed_ev and not r["evidence_types"] <= set(allowed_ev):
            fails.append("EVIDENCE_TYPE_NOT_ALLOWED")
        if official_conflict(asset_id, asset, registry, now):
            fails.append("OFFICIAL_SOURCE_CONFLICT")
        d = _finish(asset_id, fails, warnings, asset, registry, state)
        if "as_of" in request:
            d.as_of, d.as_of_source = request["as_of"], request.get("as_of_source")
        out.append(d)
    return out


def official_conflict(asset_id: str, asset: dict, registry: dict, now: str) -> bool:
    """SPEC R-4.10 (finding F-10): exactly one official source per concept and scope.

    An asset that claims to be the official source of a concept in a scope is refused when another
    readable asset claims the same concept and scope, unless the concept names which one is official
    for that scope, or the concept is already marked Contested (then the contested rules apply).
    """
    concept = asset.get("official_for")
    if not concept:
        return False
    scope = asset.get("scope", "default")
    c = registry.get("concepts", {}).get(concept, {})
    if c.get("contested"):
        return False
    claimants = sorted(
        aid for aid, a in registry.get("assets", {}).items()
        if a.get("official_for") == concept and a.get("scope", "default") == scope
        and _own_state(a, now) in READABLE)
    if len(claimants) < 2:
        return False
    declared = (c.get("official") or {}).get(scope)
    return declared != asset_id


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


def check_action(agent: dict, action_id: str, actions: dict, params: dict | None = None,
                 relied_on: list | None = None, registry: dict | None = None, now: str | None = None) -> str:
    """Governed action: declared, preconditions checked, autonomy tier respected.

    SPEC R-6.4 (finding F-05): an action that rests on earlier reads re-checks every source just
    before effect. Each relied-on decision must still match the source's version and the policy
    epoch, and the source must still be readable; otherwise STALE_SOURCE.
    """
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
    # v0.2.1: appended after the v0.2 checks, so earlier action cases keep their result.
    if action.get("requires_sources") and not relied_on:
        return "STALE_SOURCE"
    for d in relied_on or []:
        current = ((registry or {}).get("assets") or {}).get(d.get("asset_id"))
        if current is None or verify_at_enforcement(d, current, (registry or {}).get("epoch")) != "ALLOW":
            return "STALE_SOURCE"
        if effective_state(current, registry, now or "") not in READABLE:
            return "STALE_SOURCE"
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


def check_reuse(decision: dict | None, now_epoch: int, current_asset: dict | None, current_epoch: int,
                use: str = "answer", receiver: str | None = None, registry: dict | None = None,
                request: dict | None = None) -> str:
    """SPEC R-12.1a (finding F-09): held content is re-checked before every reuse, not only before
    an action: in a new answer, an action or a handoff to another agent. Content passed on without
    its decision is refused. In a handoff the receiving agent gets its own decision: authority only
    narrows when it is handed on (I6), so the receiver never inherits the sender's access."""
    if not decision:
        return "DENY:NO_DECISION"
    if decision.get("outcome") != "ALLOW":
        return "DENY"
    if now_epoch > int(decision.get("lease_expires_epoch", 0)):
        return "DENY:LEASE_EXPIRED"
    if current_asset is None:
        return "DENY:STALE_DECISION"
    v = verify_at_enforcement(decision, current_asset, current_epoch)
    if v != "ALLOW":
        return v
    if use == "handoff":
        req = dict(request or {})
        req["agent"], req["assets"] = receiver, [decision.get("asset_id")]
        d = decide_read(req, registry)[0]
        if d.outcome != "ALLOW":
            return "DENY:" + d.primary_reason
    return "ALLOW"


def check_delegation_chain(chain: list[dict], max_depth: int = 3) -> str:
    """R-12.4 delegation chain: every hop narrows (check_grant), and depth is bounded.
    chain[0] is the human-granted root; each later grant is a spawned or delegated agent."""
    if len(chain) - 1 > max_depth:
        return "DELEGATION_TOO_DEEP"
    for parent, child in zip(chain, chain[1:]):
        if check_grant(parent, child) != "OK":
            return "GRANT_INVALID"
    return "OK"
