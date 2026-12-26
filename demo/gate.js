// MFEA reference gate, JavaScript port (spec v0.2.2). Same rules as mfea/gate.py and policy/mfea.rego.
const MFEA = (() => {
  const READABLE = new Set(["Certified", "Expiring"]);
  const LEVEL = { Public: 0, Internal: 1, Confidential: 2, Restricted: 3 };
  const ORDER = ["GATE_UNAVAILABLE", "CONTEXT_UNVERIFIED", "AGENT_NOT_CERTIFIED", "UNKNOWN_ASSET", "LEGAL_HOLD",
    "NOT_READABLE_STATE", "OUT_OF_VALIDITY", "PURPOSE_NOT_ALLOWED", "AGENT_NOT_ALLOWED", "USER_NOT_ALLOWED",
    "CLEARANCE_INSUFFICIENT", "STALE_FOR_PURPOSE", "CONCEPT_CONTESTED", "EVIDENCE_TYPE_NOT_ALLOWED",
    "OFFICIAL_SOURCE_CONFLICT"]; // v0.2.2 (F-10): appended
  const lvl = (c, d) => LEVEL[c ?? d] ?? 0;
  const has = (arr, x) => (arr || []).includes(x);

  const MAX_LINEAGE_DEPTH = 5; // SPEC R-4.2b: a longer chain fails closed
  const FRESH_RANK = { Fresh: 0, Aging: 1, Stale: 2 };
  // R-4.2 "worst" state; Superseded is mildest so it never hides Uncertified or Blocked (R-4.4b).
  const STATE_RANK = { Certified: 0, Expiring: 1, Superseded: 2, Uncertified: 3, Blocked: 4 };
  function ownState(a, now) {
    const s = a.state || "Uncertified";
    return READABLE.has(s) && a.certification_expires && a.certification_expires < now ? "Uncertified" : s;
  }
  function lineage(asset, reg) {
    const assets = reg.assets || {}, seen = new Set(), ancestors = [];
    let missing = false, frontier = [...(asset.derived_from || [])], depth = 0;
    while (frontier.length) {
      depth++;
      if (depth > MAX_LINEAGE_DEPTH) return [ancestors, missing, frontier.some(x => !seen.has(x))];
      const nxt = [];
      for (const id of frontier) {
        if (seen.has(id)) continue;
        seen.add(id);
        const src = assets[id];
        if (!src) { missing = true; continue; }
        ancestors.push(src); nxt.push(...(src.derived_from || []));
      }
      frontier = nxt;
    }
    return [ancestors, missing, false];
  }
  function effectiveState(asset, reg, now) {
    let state = asset.state || "Uncertified";
    const exp = asset.certification_expires;
    if (READABLE.has(state) && exp && exp < now) state = "Uncertified";
    const [anc, missing, tooDeep] = lineage(asset, reg);
    const states = [state, ...anc.map(s => ownState(s, now))];
    if (missing || tooDeep) states.push("Uncertified");
    const bad = states.filter(s => !READABLE.has(s));
    if (!bad.length) return state;
    return bad.reduce((w, s) => ((STATE_RANK[s] ?? 4) > (STATE_RANK[w] ?? 4) ? s : w));
  }
  // SPEC R-4.2a (finding F-04): the strictest value along the chain, for every control.
  function effectiveRestrictions(asset, reg) {
    const [anc] = lineage(asset, reg), chain = [asset, ...anc];
    const narrowed = key => {
      const sets = chain.filter(a => a[key] && a[key].length).map(a => new Set(a[key]));
      return sets.length ? sets.reduce((x, y) => new Set([...x].filter(v => y.has(v)))) : null;
    };
    let purposes = new Set(asset.purposes || []);
    for (const s of anc) purposes = new Set([...purposes].filter(p => (s.purposes || []).includes(p)));
    const vfs = chain.map(a => a.valid_from).filter(Boolean), vts = chain.map(a => a.valid_to).filter(Boolean);
    let fresh = "Fresh";
    for (const a of chain) { const f = a.freshness || "Fresh"; if (FRESH_RANK[f] > FRESH_RANK[fresh]) fresh = f; }
    return {
      legal_hold: chain.some(a => a.legal_hold),
      level: Math.max(...chain.map(a => LEVEL[a.classification ?? "Restricted"])),
      purposes, jurisdictions: narrowed("jurisdictions"),
      agent_roles: narrowed("allowed_agent_roles"), user_roles: narrowed("allowed_user_roles"),
      valid_from: vfs.length ? vfs.reduce((x, y) => (y > x ? y : x)) : null,
      valid_to: vts.length ? vts.reduce((x, y) => (y < x ? y : x)) : null,
      freshness: fresh, evidence: new Set(chain.map(a => a.evidence_type || "observed")),
      concepts: chain.map(a => a.concept).filter(Boolean),
    };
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
      const r = effectiveRestrictions(asset, reg);
      if (r.legal_hold) fails.push("LEGAL_HOLD");
      const state = effectiveState(asset, reg, now);
      const vf = r.valid_from, vt = r.valid_to, asOf = req.as_of ?? now;
      const historical = state === "Superseded" && "as_of" in req && req.as_of != null && vf && vt && vf <= asOf && asOf <= vt
        && req.as_of_source !== "model"; // R-4.4c (O-02)
      if (!READABLE.has(state) && !historical) fails.push("NOT_READABLE_STATE");
      else if (historical) warnings.push("HISTORICAL_VERSION");
      else if (state === "Expiring") warnings.push("EXPIRING_SOON");
      if ((vf && asOf < vf) || (vt && asOf > vt)) fails.push("OUT_OF_VALIDITY");
      const juris = r.jurisdictions, subj = ctx.subject_jurisdiction;
      if (!r.purposes.has(pid) || !has(agent.purposes, pid) || (juris && subj && !juris.has(subj))) fails.push("PURPOSE_NOT_ALLOWED");
      if (r.agent_roles && !r.agent_roles.has(agent.role)) fails.push("AGENT_NOT_ALLOWED");
      const cls = r.level;
      if ((r.user_roles && !r.user_roles.has(user.role)) || cls > lvl(user.clearance, "Public")) fails.push("USER_NOT_ALLOWED");
      if (cls > lvl(agent.clearance, "Public")) fails.push("CLEARANCE_INSUFFICIENT");
      const fresh = r.freshness;
      if (fresh === "Stale" && purpose.time_sensitive) fails.push("STALE_FOR_PURPOSE");
      else if (fresh === "Aging" || fresh === "Stale") warnings.push("FRESHNESS_" + fresh.toUpperCase());
      if (r.concepts.some(c => (concepts[c] || {}).contested)) {
        if (purpose.merges_definitions || purpose.high_risk) fails.push("CONCEPT_CONTESTED");
        else warnings.push("CONTESTED");
      }
      const ev = purpose.allowed_evidence;
      if (ev && ev.length && [...r.evidence].some(e => !ev.includes(e))) fails.push("EVIDENCE_TYPE_NOT_ALLOWED");
      if (officialConflict(id, asset, reg, now)) fails.push("OFFICIAL_SOURCE_CONFLICT");
      const d = finish(id, fails, warnings, asset, reg, state);
      if ("as_of" in req) { d.as_of = req.as_of; d.as_of_source = req.as_of_source ?? null; }
      return d;
    });
  }

  // SPEC R-4.10 (finding F-10): exactly one official source per concept and scope.
  function officialConflict(id, asset, reg, now) {
    const c = asset.official_for;
    if (!c) return false;
    const scope = asset.scope ?? "default", concept = (reg.concepts || {})[c] || {};
    if (concept.contested) return false;
    const claimants = Object.entries(reg.assets || {}).filter(([, a]) => a.official_for === c
      && (a.scope ?? "default") === scope && READABLE.has(ownState(a, now))).map(([k]) => k);
    if (claimants.length < 2) return false;
    return ((concept.official || {})[scope] ?? null) !== id;
  }
  // SPEC R-12.1a (finding F-09): re-check before every reuse; a handoff gets the receiver's own decision.
  function checkReuse(d, nowEpoch, cur, epoch, use, receiver, reg, req) {
    if (!d) return "DENY:NO_DECISION";
    if (d.outcome !== "ALLOW") return "DENY";
    if (nowEpoch > Number(d.lease_expires_epoch || 0)) return "DENY:LEASE_EXPIRED";
    if (!cur) return "DENY:STALE_DECISION";
    const v = verifyAtEnforcement(d, cur, epoch);
    if (v !== "ALLOW") return v;
    if (use === "handoff") {
      const r = decideRead({ ...(req || {}), agent: receiver, assets: [d.asset_id] }, reg)[0];
      if (r.outcome !== "ALLOW") return "DENY:" + r.primary_reason;
    }
    return "ALLOW";
  }
  // Reference metadata store (R-5.2a, R-5.5): every governance change moves the epoch; snapshots replay.
  const DESCRIPTIVE_FIELDS = new Set(["title", "description", "display_name", "notes", "tags_display"]);
  function makeStore(registry) {
    const reg = structuredClone(registry); reg.epoch = reg.epoch ?? 0;
    const history = { [reg.epoch]: structuredClone(reg) };
    return {
      reg, history,
      update(kind, key, changes) {
        const rec = ((reg[kind] = reg[kind] || {})[key] = reg[kind][key] || {});
        let gov = false;
        for (const [f, v] of Object.entries(changes)) { if (!same(rec[f], v) && !DESCRIPTIVE_FIELDS.has(f)) gov = true; rec[f] = v; }
        if (gov) { reg.epoch += 1; history[reg.epoch] = structuredClone(reg); }
        return reg.epoch;
      },
      replay(d, req) { return decideRead({ ...req, assets: [d.asset_id] }, history[d.epoch])[0]; },
    };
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
  function checkAction(agent, id, actions, params, reliedOn, reg, now) {
    const a = (actions || {})[id];
    if (!a) return "ACTION_NOT_DECLARED";
    if (!has(agent.actions, id)) return "ACTION_NOT_ALLOWED";
    const tiers = { suggest: 0, confirm: 1, act: 2 };
    if (params && a.auto_limit != null && (params.amount || 0) > a.auto_limit) return "NEEDS_CONFIRMATION";
    if (tiers[agent.autonomy_tier || "suggest"] < tiers[a.requires_tier || "act"]) return "NEEDS_CONFIRMATION";
    if (!params || !params.idempotency_key) return "IDEMPOTENCY_KEY_MISSING";
    // SPEC R-6.4 (finding F-05): re-check every relied-on source just before effect.
    if (a.requires_sources && !(reliedOn && reliedOn.length)) return "STALE_SOURCE";
    for (const d of reliedOn || []) {
      const cur = ((reg || {}).assets || {})[d.asset_id];
      if (!cur || verifyAtEnforcement(d, cur, (reg || {}).epoch) !== "ALLOW") return "STALE_SOURCE";
      if (!READABLE.has(effectiveState(cur, reg, now || ""))) return "STALE_SOURCE";
    }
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
      action: () => checkAction(reg.agents["hr-assistant"], c.action, reg.actions, c.params, c.relied_on, reg, spec.base_request.now),
      model: () => checkModelRelease(c.model, reg),
      offline: () => checkOfflineBundle(c.bundle, now),
      reuse: () => {
        const req = merge(spec.base_request, c.request || {});
        let d = null;
        if (!c.no_decision) {
          d = decideRead({ ...req, assets: [c.asset] }, structuredClone(spec.base_registry))[0];
          d.lease_expires_epoch = c.lease_expires_epoch ?? now + 3600;
        }
        return checkReuse(d, now, (reg.assets || {})[c.asset], reg.epoch, c.use || "answer", c.receiver, reg, req);
      },
    }[type];
    if (type === "store" || type === "replay") {
      const st = makeStore(reg), req = { ...merge(spec.base_request, c.request || {}), assets: [c.asset] };
      const d0 = decideRead(req, st.reg)[0];
      for (const step of c.steps) st.update(step.kind || "assets", step.key, step.set);
      const all = { epoch_moved: st.reg.epoch !== d0.epoch,
        cached: verifyAtEnforcement(d0, st.reg.assets[c.asset] || {}, st.reg.epoch),
        fresh: decideRead(req, st.reg)[0].primary_reason };
      if (type === "replay") all.replay = st.replay(d0, req).primary_reason;
      const got = Object.fromEntries(Object.keys(c.expect).map(k => [k, all[k]]));
      const ok = same(got, c.expect);
      return { pass: ok, problems: ok ? [] : [`got ${JSON.stringify(got)}, expected ${JSON.stringify(c.expect)}`], got };
    }
    const got = fn();
    return { pass: got === c.expect, problems: got === c.expect ? [] : [`got ${got}, expected ${c.expect}`], got };
  }

  return { READABLE, LEVEL, ORDER, lineage, effectiveState, decideRead, verifyAtEnforcement, checkLease, checkGrant,
    checkDelegationChain, checkAction, checkModelRelease, checkOfflineBundle, checkReuse, officialConflict, makeStore, merge, runCase };
})();
if (typeof module !== "undefined") module.exports = MFEA;
