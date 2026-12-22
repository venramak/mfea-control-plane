-- MFEA core ontology as a relational schema (kit v0.1).
-- Twelve classes: Concept, Contest, Owner, Asset, Version, Certification (with trust state),
-- Policy, Purpose, AgentCard, GovernedAction, Decision, plus User for the "acting for" side.
-- Any catalog (Knowledge Catalog, Collibra, Alation, Purview, DataHub) can be mirrored into these tables.

CREATE TABLE owner        (id TEXT PRIMARY KEY, name TEXT, role TEXT);
CREATE TABLE concept      (id TEXT PRIMARY KEY, definition TEXT, unit TEXT, owner_id TEXT REFERENCES owner(id));
CREATE TABLE concept_scope(concept_id TEXT REFERENCES concept(id), scope TEXT, definition TEXT, official_asset_id TEXT);
CREATE TABLE contest      (concept_id TEXT REFERENCES concept(id), raised_by TEXT, resolver_id TEXT REFERENCES owner(id), opened TEXT, closed TEXT);
CREATE TABLE asset        (id TEXT PRIMARY KEY, type TEXT, concept_id TEXT REFERENCES concept(id), owner_id TEXT REFERENCES owner(id), classification TEXT);
CREATE TABLE version      (asset_id TEXT REFERENCES asset(id), version TEXT, created TEXT, replaced_by TEXT, replaced_on TEXT, PRIMARY KEY (asset_id, version));
CREATE TABLE certification(asset_id TEXT REFERENCES asset(id), version TEXT, state TEXT, certified_by TEXT REFERENCES owner(id),
                           checked_by TEXT REFERENCES owner(id), blind_check_agreed INTEGER, certified_on TEXT, expires TEXT);
CREATE TABLE purpose      (id TEXT PRIMARY KEY, time_sensitive INTEGER, high_risk INTEGER);
CREATE TABLE policy       (asset_id TEXT REFERENCES asset(id), purpose_id TEXT REFERENCES purpose(id), min_clearance TEXT);
CREATE TABLE agent_card   (id TEXT PRIMARY KEY, owner_id TEXT REFERENCES owner(id), state TEXT, autonomy_tier TEXT, clearance TEXT, expires TEXT);
CREATE TABLE agent_purpose(agent_id TEXT REFERENCES agent_card(id), purpose_id TEXT REFERENCES purpose(id));
CREATE TABLE governed_action(id TEXT PRIMARY KEY, asset_type TEXT, precondition TEXT, effect TEXT, reversible INTEGER, requires_tier TEXT);
CREATE TABLE agent_action (agent_id TEXT REFERENCES agent_card(id), action_id TEXT REFERENCES governed_action(id));
CREATE TABLE app_user     (id TEXT PRIMARY KEY, clearance TEXT);
CREATE TABLE decision     (id TEXT PRIMARY KEY, ts TEXT, agent_id TEXT, user_id TEXT, asset_id TEXT, version TEXT, purpose_id TEXT,
                           outcome TEXT, primary_reason TEXT, mode TEXT, answer_id TEXT,
                           resolved_by TEXT REFERENCES owner(id), resolved_on TEXT);
CREATE TABLE semantic_asset_link(asset_id TEXT REFERENCES asset(id), concept_id TEXT REFERENCES concept(id));
