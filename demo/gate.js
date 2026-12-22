// MFEA reference gate, JavaScript port (spec v0.2). Same rules as mfea/gate.py and policy/mfea.rego.
const MFEA = (() => {
  const READABLE = new Set(["Certified", "Expiring"]);
  const LEVEL = { Public: 0, Internal: 1, Confidential: 2, Restricted: 3 };
  const ORDER = ["GATE_UNAVAILABLE", "CONTEXT_UNVERIFIED", "AGENT_NOT_CERTIFIED", "UNKNOWN_ASSET", "LEGAL_HOLD",
    "NOT_READABLE_STATE", "OUT_OF_VALIDITY", "PURPOSE_NOT_ALLOWED", "AGENT_NOT_ALLOWED", "USER_NOT_ALLOWED",
    "CLEARANCE_INSUFFICIENT", "STALE_FOR_PURPOSE", "CONCEPT_CONTESTED", "EVIDENCE_TYPE_NOT_ALLOWED"];
  const lvl = (c, d) => LEVEL[c ?? d] ?? 0;
  const has = (arr, x) => (arr || []).includes(x);

  function effectiveState(asset, reg, now, depth = 0) {
    let state = asset.state || "Uncertified";
    const exp = asset.certification_expires;
    if (READABLE.has(state) && exp && exp < now) state = "Uncertified";
    if (depth < 5) {
      for (const id of asset.derived_from || []) {
        const src = (reg.assets || {})[id];
        const s = src ? effectiveState(src, reg, now, depth + 1) : "Uncertified";
        if (!READABLE.has(s)) return READABLE.has(state) ? s : state;
      }
    }
    return state;
  }

  function contextOk(ctx, reg, nowEpoch) {
    const c = ctx && ctx.claims;
    if (!c) return false;
    return has(reg.trusted_issuers, c.iss) && c.aud === reg.gate_id && Number(c.exp || 0) > nowEpoch && !!c.signature_valid;
  }

  function decideRead(req, reg) {
    const targets = req.assets || [];
    if (reg == null) return targets.map(a => ({ asset_id: a, outcome: "DENY", primary_reason: "GATE_UNAVAILABLE",
      all_failed_checks: ["GATE_UNAVAILABLE"], warnings: [], state: null, resource_version: null, owner: null, successor: null, epoch: null }));
    const now = req.now, nowEpoch = Number(req.now_epoch || 0), pid = req.purpose;
    const ctx = req.context || {}, claims = ctx.claims || {};
    const agent = (reg.agents || {})[req.agent] || {};
    const user = (reg.users || {})[claims.sub] || {};
    const purpose = (reg.purposes || {})[pid] || {};
    const concepts = reg.concepts || {};
    const common = [];
    if (!contextOk(ctx, reg, nowEpoch)) common.push("CONTEXT_UNVERIFIED");
    let agentState = agent.state || "Uncertified";
    if (agent.certification_expires && agent.certification_expires < now && READABLE.has(agentState)) agentState = "Uncertified";
    if (agent.certified_definition_hash && req.agent_definition_hash !== agent.certified_definition_hash) agentState = "Uncertified";
    if (!READABLE.has(agentState)) common.push("AGENT_NOT_CERTIFIED");

    return targets.map(id => {
      const fails = [...common], warnings = [];
      const asset = (reg.assets || {})[id];
      if (!asset) { fails.push("UNKNOWN_ASSET"); return finish(id, fails, warnings, null, reg, null); }
      if (asset.legal_hold) fails.push("LEGAL_HOLD");
      const state = effectiveState(asset, reg, now);
      const vf = asset.valid_from, vt = asset.valid_to, asOf = req.as_of ?? now;
      const historical = state === "Superseded" && "as_of" in req && req.as_of != null && vf && vt && vf <= asOf && asOf <= vt;
      if (!READABLE.has(state) && !historical) fails.push("NOT_READABLE_STATE");
      else if (historical) warnings.push("HISTORICAL_VERSION");
      else if (state === "Expiring") warnings.push("EXPIRING_SOON");
      if ((vf && asOf < vf) || (vt && asOf > vt)) fails.push("OUT_OF_VALIDITY");
      const juris = asset.jurisdictions, subj = ctx.subject_jurisdiction;
      if (!has(asset.purposes, pid) || !has(agent.purposes, pid) || (juris && juris.length && subj && !juris.includes(subj))) fails.push("PURPOSE_NOT_ALLOWED");
      const roles = asset.allowed_agent_roles;
      if (roles && roles.length && !roles.includes(agent.role)) fails.push("AGENT_NOT_ALLOWED");
      const uroles = asset.allowed_user_roles, cls = lvl(asset.classification, "Restricted");
      if ((uroles && uroles.length && !uroles.includes(user.role)) || cls > lvl(user.clearance, "Public")) fails.push("USER_NOT_ALLOWED");
      if (cls > lvl(agent.clearance, "Public")) fails.push("CLEARANCE_INSUFFICIENT");
      const fresh = asset.freshness || "Fresh";
      if (fresh === "Stale" && purpose.time_sensitive) fails.push("STALE_FOR_PURPOSE");
      else if (fresh === "Aging" || fresh === "Stale") warnings.push("FRESHNESS_" + fresh.toUpperCase());
      const concept = concepts[asset.concept] || {};
      if (concept.contested) {
        if (purpose.merges_definitions || purpose.high_risk) fails.push("CONCEPT_CONTESTED");
        else warnings.push("CONTESTED");
      }
      const ev = purpose.allowed_evidence;
      if (ev && ev.length && !ev.includes(asset.evidence_type || "observed")) fails.push("EVIDENCE_TYPE_NOT_ALLOWED");
      return finish(id, fails, warnings, asset, reg, state);
    });
  }

  function finish(id, fails, warnings, asset, reg, state) {
    const f = [...new Set(fails)].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
    let successor = null;
    if (asset && asset.superseded_by) {
      const s = (reg.assets || {})[asset.superseded_by];
      if (s && READABLE.has(s.state) && !s.legal_hold) successor = asset.superseded_by;
    }
    return { asset_id: id, outcome: f.length ? "DENY" : "ALLOW", primary_reason: f[0] || "NONE", all_failed_checks: f,
      warnings: f.length ? [] : warnings, state, resource_version: asset ? asset.version ?? null : null,
      owner: asset ? asset.owner ?? null : null, successor, epoch: reg.epoch ?? null };
  }

  const verifyAtEnforcement = (d, cur, epoch) => d.outcome !== "ALLOW" ? "DENY"
    : (d.resource_version !== cur.version || d.epoch !== epoch) ? "DENY:STALE_DECISION" : "ALLOW";
  const checkLease = (d, nowEpoch, cur, epoch) => d.outcome !== "ALLOW" ? "DENY"
    : nowEpoch > Number(d.lease_expires_epoch || 0) ? "DENY:LEASE_EXPIRED" : verifyAtEnforcement(d, cur, epoch);
  function checkGrant(p, c) {
    for (const k of ["assets", "purposes", "actions"]) if (!(c[k] || []).every(x => (p[k] || []).includes(x))) return "GRANT_INVALID";
    return (c.expires || "") > (p.expires || "") ? "GRANT_INVALID" : "OK";
  }
  function checkDelegationChain(chain, maxDepth = 3) {
    if (chain.length - 1 > maxDepth) return "DELEGATION_TOO_DEEP";
    for (let i = 1; i < chain.length; i++) if (checkGrant(chain[i - 1], chain[i]) !== "OK") return "GRANT_INVALID";
    return "OK";
  }
  function checkAction(agent, id, actions, params) {
    const a = (actions || {})[id];
    if (!a) return "ACTION_NOT_DECLARED";
    if (!has(agent.actions, id)) return "ACTION_NOT_ALLOWED";
    const tiers = { suggest: 0, confirm: 1, act: 2 };
    if (params && a.auto_limit != null && (params.amount || 0) > a.auto_limit) return "NEEDS_CONFIRMATION";
    if (tiers[agent.autonomy_tier || "suggest"] < tiers[a.requires_tier || "act"]) return "NEEDS_CONFIRMATION";
    if (!params || !params.idempotency_key) return "IDEMPOTENCY_KEY_MISSING";
    return "ALLOW";
  }
  function checkModelRelease(model, reg) {
    let top = 0;
    for (const id of model.trained_on || []) {
      const s = (reg.assets || {})[id];
      if (!s || !has(s.purposes, "training")) return "MODEL_LINEAGE_VIOLATION";
      top = Math.max(top, lvl(s.classification, "Restricted"));
    }
    if (lvl(model.classification, "Public") < top) return "MODEL_LINEAGE_VIOLATION";
    if (!(model.evaluation || {}).passed) return "MODEL_NOT_EVALUATED";
    return "OK";
  }
  const checkOfflineBundle = (b, nowEpoch) => (!b.signature_valid || nowEpoch > Number(b.expires_epoch || 0)) ? "GATE_UNAVAILABLE" : "OK";

  // ---- conformance runner ----
  const isObj = v => v && typeof v === "object" && !Array.isArray(v);
  function merge(base, patch) {
    if (!isObj(base) || !isObj(patch)) return structuredClone(patch);
    const out = structuredClone(base);
    for (const [k, v] of Object.entries(patch)) out[k] = isObj(v) && isObj(out[k]) ? merge(out[k], v) : structuredClone(v);
    return out;
  }
  const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
  function runCase(spec, c) {
    const reg = c.registry_null ? null : merge(spec.base_registry, c.registry || {});
    const type = c.type || "read", now = spec.base_request.now_epoch;
    if (type === "read") {
      const req = merge(spec.base_request, c.request || {});
      const got = Object.fromEntries(decideRead(req, reg).map(d => [d.asset_id, d]));
      const problems = [];
      for (const [aid, exp] of Object.entries(c.expect))
        for (const [k, v] of Object.entries(exp)) if (!same(got[aid] && got[aid][k], v)) problems.push(`${aid}.${k}: got ${JSON.stringify(got[aid] && got[aid][k])}, expected ${JSON.stringify(v)}`);
      return { pass: !problems.length, problems, req, reg, decisions: got };
    }
    const fn = {
      enforce: () => verifyAtEnforcement(c.decision, c.current_asset, c.current_epoch),
      lease: () => checkLease(c.decision, now, c.current_asset, c.current_epoch),
      grant: () => checkGrant(c.parent, c.child),
      chain: () => checkDelegationChain(c.chain, c.max_depth ?? 3),
      action: () => checkAction(reg.agents["hr-assistant"], c.action, reg.actions, c.params),
      model: () => checkModelRelease(c.model, reg),
      offline: () => checkOfflineBundle(c.bundle, now),
    }[type];
    const got = fn();
    return { pass: got === c.expect, problems: got === c.expect ? [] : [`got ${got}, expected ${c.expect}`], got };
  }

  return { READABLE, LEVEL, ORDER, effectiveState, decideRead, verifyAtEnforcement, checkLease, checkGrant,
    checkDelegationChain, checkAction, checkModelRelease, checkOfflineBundle, merge, runCase };
})();
if (typeof module !== "undefined") module.exports = MFEA;
