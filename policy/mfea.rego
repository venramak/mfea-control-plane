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

# ---- per-asset state, with lineage (one and two levels) ----
own_state(a) := lapse(object.get(a, "state", "Uncertified"), object.get(a, "certification_expires", ""))

src_state(id) := own_state(reg.assets[id]) if reg.assets[id]
else := "Uncertified"

bad_source(a) := s if {
	some id in object.get(a, "derived_from", [])
	s := src_state(id)
	not s in readable
}

bad_source(a) := s if {
	some id in object.get(a, "derived_from", [])
	src := reg.assets[id]
	some id2 in object.get(src, "derived_from", [])
	s := src_state(id2)
	not s in readable
}

eff_state(a) := s if {
	s0 := own_state(a)
	s0 in readable
	some s in {x | x := bad_source(a)}
} else := own_state(a)

# ---- per-asset failures ----
fails(id) := common | {"UNKNOWN_ASSET"} if not reg.assets[id]

fails(id) := common | asset_fails(reg.assets[id]) if reg.assets[id]

asset_fails(a) := {f | some f in order; chk(f, a)}

chk("LEGAL_HOLD", a) if object.get(a, "legal_hold", false) == true

chk("NOT_READABLE_STATE", a) if {
	not eff_state(a) in readable
	not historical(a)
}

# SPEC R-4.4b (finding F-02): as-of reads of a Superseded version inside its validity period.
historical(a) if {
	eff_state(a) == "Superseded"
	req.as_of
	a.valid_from <= req.as_of
	req.as_of <= a.valid_to
}

chk("OUT_OF_VALIDITY", a) if {
	vf := object.get(a, "valid_from", "")
	vf != ""
	object.get(req, "as_of", req.now) < vf
}

chk("OUT_OF_VALIDITY", a) if {
	vt := object.get(a, "valid_to", "")
	vt != ""
	object.get(req, "as_of", req.now) > vt
}

chk("PURPOSE_NOT_ALLOWED", a) if not req.purpose in object.get(a, "purposes", [])

chk("PURPOSE_NOT_ALLOWED", a) if not req.purpose in object.get(agent, "purposes", [])

chk("PURPOSE_NOT_ALLOWED", a) if {
	j := object.get(a, "jurisdictions", [])
	count(j) > 0
	subj := object.get(object.get(req, "context", {}), "subject_jurisdiction", "")
	subj != ""
	not subj in j
}

chk("AGENT_NOT_ALLOWED", a) if {
	r := object.get(a, "allowed_agent_roles", [])
	count(r) > 0
	not object.get(agent, "role", "") in r
}

chk("USER_NOT_ALLOWED", a) if {
	r := object.get(a, "allowed_user_roles", [])
	count(r) > 0
	not object.get(user, "role", "") in r
}

chk("USER_NOT_ALLOWED", a) if {
	level[object.get(a, "classification", "Restricted")] > level[object.get(user, "clearance", "Public")]
}

chk("CLEARANCE_INSUFFICIENT", a) if {
	level[object.get(a, "classification", "Restricted")] > level[object.get(agent, "clearance", "Public")]
}

chk("STALE_FOR_PURPOSE", a) if {
	object.get(a, "freshness", "Fresh") == "Stale"
	object.get(purpose, "time_sensitive", false) == true
}

contested(a) if object.get(object.get(object.get(reg, "concepts", {}), object.get(a, "concept", ""), {}), "contested", false) == true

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
	not object.get(a, "evidence_type", "observed") in allowed
}
