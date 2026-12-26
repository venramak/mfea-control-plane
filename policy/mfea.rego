# MFEA read decision in Rego (Open Policy Agent 1.x).
# A second implementation of SPEC.md section 4, written separately from
# mfea/gate.py. The conformance runner checks that both return the same
# outcome, primary reason and failed-check list for every case.
package mfea

import rego.v1

readable := {"Certified", "Expiring"}

level := {"Public": 0, "Internal": 1, "Confidential": 2, "Restricted": 3}

order := [
	"GATE_UNAVAILABLE", "CONTEXT_UNVERIFIED", "AGENT_NOT_CERTIFIED", "UNKNOWN_ASSET",
	"LEGAL_HOLD", "NOT_READABLE_STATE", "OUT_OF_VALIDITY", "PURPOSE_NOT_ALLOWED",
	"AGENT_NOT_ALLOWED", "USER_NOT_ALLOWED", "CLEARANCE_INSUFFICIENT",
	"STALE_FOR_PURPOSE", "CONCEPT_CONTESTED",
	"EVIDENCE_TYPE_NOT_ALLOWED", # v0.2: appended, never inserted
	"OFFICIAL_SOURCE_CONFLICT", # v0.2.2 (F-10): appended, never inserted
]

req := input.request

reg := input.registry

raw_claims := object.get(object.get(req, "context", {}), "claims", {})

# SPEC R-4.3: absent or null claims mean an unknown user with no clearance (finding F-01).
claims := raw_claims if is_object(raw_claims)
else := {}

agent := object.get(object.get(reg, "agents", {}), req.agent, {})

user := object.get(object.get(reg, "users", {}), object.get(claims, "sub", ""), {})

purpose := object.get(object.get(reg, "purposes", {}), req.purpose, {})

# ---- request-level checks ----
context_ok if {
	claims.iss in object.get(reg, "trusted_issuers", [])
	claims.aud == reg.gate_id
	claims.exp > req.now_epoch
	claims.signature_valid == true
}

agent_state := "Uncertified" if {
	h := object.get(agent, "certified_definition_hash", "")
	h != ""
	object.get(req, "agent_definition_hash", "") != h
} else := s if {
	s0 := object.get(agent, "state", "Uncertified")
	exp := object.get(agent, "certification_expires", "")
	s := lapse(s0, exp)
}

lapse(s, exp) := "Uncertified" if {
	s in readable
	exp != ""
	exp < req.now
} else := s

common contains "CONTEXT_UNVERIFIED" if not context_ok

common contains "AGENT_NOT_CERTIFIED" if not agent_state in readable

# ---- per-asset lineage (SPEC R-4.2, R-4.2a, R-4.2b) ----
# Sources are followed up to five hops. A missing source or a longer chain fails closed.
own_state(a) := lapse(object.get(a, "state", "Uncertified"), object.get(a, "certification_expires", ""))

srcs(ids) := {s | some i in ids; some s in object.get(object.get(reg.assets, i, {}), "derived_from", [])}

hop1(a) := {s | some s in object.get(a, "derived_from", [])}

hop2(a) := srcs(hop1(a))

hop3(a) := srcs(hop2(a))

hop4(a) := srcs(hop3(a))

hop5(a) := srcs(hop4(a))

anc_ids(a) := (((hop1(a) | hop2(a)) | hop3(a)) | hop4(a)) | hop5(a)

ancestors(a) := [reg.assets[i] | some i in anc_ids(a); reg.assets[i]]

lineage_broken(a) if {
	some i in anc_ids(a)
	not reg.assets[i]
}

lineage_broken(a) if count(srcs(hop5(a)) - anc_ids(a)) > 0

chain(a) := array.concat([a], ancestors(a))

# R-4.2 "worst" state. Superseded is the mildest non-readable state, so an as-of read (R-4.4b)
# never unlocks an item that also has an Uncertified or Blocked source.
state_rank := {"Certified": 0, "Expiring": 1, "Superseded": 2, "Uncertified": 3, "Blocked": 4}

rank(s) := state_rank[s] if state_rank[s]
else := 4

bad_states(a) := {s | some x in chain(a); s := own_state(x); not s in readable} | {"Uncertified" | lineage_broken(a)}

eff_state(a) := own_state(a) if count(bad_states(a)) == 0
else := s if {
	worst := max({rank(x) | some x in bad_states(a)})
	some s in bad_states(a)
	rank(s) == worst
}

# R-4.2a (finding F-04): the strictest value along the chain, for every control.
eff_hold(a) if {
	some x in chain(a)
	object.get(x, "legal_hold", false) == true
}

eff_level(a) := max({level[object.get(x, "classification", "Restricted")] | some x in chain(a)})

purpose_ok(a) if {
	every x in chain(a) {
		req.purpose in object.get(x, "purposes", [])
	}
}

restricted_out(key, a, v) if {
	some x in chain(a)
	r := object.get(x, key, [])
	count(r) > 0
	not v in r
}

has_key(key, a) if {
	some x in chain(a)
	count(object.get(x, key, [])) > 0
}

eff_vf(a) := max({x.valid_from | some x in chain(a); object.get(x, "valid_from", "") != ""})

eff_vt(a) := min({x.valid_to | some x in chain(a); object.get(x, "valid_to", "") != ""})

fresh_rank := {"Fresh": 0, "Aging": 1, "Stale": 2}

eff_stale(a) if {
	some x in chain(a)
	object.get(x, "freshness", "Fresh") == "Stale"
}

# ---- per-asset failures ----
fails(id) := common | {"UNKNOWN_ASSET"} if not reg.assets[id]

fails(id) := (common | asset_fails(reg.assets[id])) | {"OFFICIAL_SOURCE_CONFLICT" | official_conflict(id)} if reg.assets[id]

# SPEC R-4.10 (finding F-10): exactly one official source per concept and scope.
official_conflict(id) if {
	a := reg.assets[id]
	c := a.official_for
	scope := object.get(a, "scope", "default")
	concept := object.get(object.get(reg, "concepts", {}), c, {})
	not object.get(concept, "contested", false) == true
	claimants := {k |
		some k, x in reg.assets
		object.get(x, "official_for", "") == c
		object.get(x, "scope", "default") == scope
		own_state(x) in readable
	}
	count(claimants) > 1
	object.get(object.get(concept, "official", {}), scope, "") != id
}

asset_fails(a) := {f | some f in order; chk(f, a)}

chk("LEGAL_HOLD", a) if eff_hold(a)

chk("NOT_READABLE_STATE", a) if {
	not eff_state(a) in readable
	not historical(a)
}

# SPEC R-4.4b (finding F-02): as-of reads of a Superseded version inside its validity period.
historical(a) if {
	eff_state(a) == "Superseded"
	req.as_of
	object.get(req, "as_of_source", "") != "model" # R-4.4c (O-02): a model-inferred date never unlocks
	eff_vf(a) <= req.as_of
	req.as_of <= eff_vt(a)
}

chk("OUT_OF_VALIDITY", a) if {
	object.get(req, "as_of", req.now) < eff_vf(a)
}

chk("OUT_OF_VALIDITY", a) if {
	object.get(req, "as_of", req.now) > eff_vt(a)
}

chk("PURPOSE_NOT_ALLOWED", a) if not purpose_ok(a)

chk("PURPOSE_NOT_ALLOWED", a) if not req.purpose in object.get(agent, "purposes", [])

chk("PURPOSE_NOT_ALLOWED", a) if {
	subj := object.get(object.get(req, "context", {}), "subject_jurisdiction", "")
	subj != ""
	restricted_out("jurisdictions", a, subj)
}

chk("AGENT_NOT_ALLOWED", a) if restricted_out("allowed_agent_roles", a, object.get(agent, "role", ""))

chk("USER_NOT_ALLOWED", a) if restricted_out("allowed_user_roles", a, object.get(user, "role", ""))

chk("USER_NOT_ALLOWED", a) if {
	eff_level(a) > level[object.get(user, "clearance", "Public")]
}

chk("CLEARANCE_INSUFFICIENT", a) if {
	eff_level(a) > level[object.get(agent, "clearance", "Public")]
}

chk("STALE_FOR_PURPOSE", a) if {
	eff_stale(a)
	object.get(purpose, "time_sensitive", false) == true
}

contested(a) if {
	some x in chain(a)
	object.get(object.get(object.get(reg, "concepts", {}), object.get(x, "concept", ""), {}), "contested", false) == true
}

chk("CONCEPT_CONTESTED", a) if {
	contested(a)
	object.get(purpose, "merges_definitions", false) == true
}

chk("CONCEPT_CONTESTED", a) if {
	contested(a)
	object.get(purpose, "high_risk", false) == true
}

ordered(fs) := [f | some f in order; f in fs]

# ---- result ----
decisions := [{"asset_id": id, "outcome": "DENY", "primary_reason": "GATE_UNAVAILABLE", "all_failed_checks": ["GATE_UNAVAILABLE"]} |
	some id in req.assets
] if {
	input.registry == null
} else := [{"asset_id": id, "outcome": out, "primary_reason": pr, "all_failed_checks": of} |
	some id in req.assets
	of := ordered(fails(id))
	out := outcome(of)
	pr := primary(of)
]

outcome(of) := "DENY" if count(of) > 0
else := "ALLOW"

primary(of) := of[0] if count(of) > 0
else := "NONE"

# v0.2 R-12.2 evidence type
chk("EVIDENCE_TYPE_NOT_ALLOWED", a) if {
	allowed := object.get(purpose, "allowed_evidence", [])
	count(allowed) > 0
	some x in chain(a)
	not object.get(x, "evidence_type", "observed") in allowed
}
