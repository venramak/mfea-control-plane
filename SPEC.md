# MFEA Control Plane Specification, version 0.2.2 (draft for implementation)

Status: draft, version 0.2.2 (fixes findings F-04 to F-10, five of them from public review; every v0.1, v0.2 and v0.2.1 case still passes). Companion to the whitepaper *Governing Enterprise Data for AI Agents: MFEA 2.0*.
Licence: Apache-2.0 for code; CC BY 4.0 for this text.

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are to be read as described in RFC 2119 and RFC 8174 when, and only when, they appear in capitals.

Every requirement has an identifier (R-x.y) and, where it can be tested, the conformance cases that test it (`conformance/cases.yaml`). A requirement with no case is marked *untested in v0.1*.

## 1. Scope and guarantee boundary

This specification defines one decision, *may this agent, acting for this user, read or act on this resource, for this purpose, now?*, together with its inputs, its outputs, its log, and the conditions under which the answer can be trusted.

| The control plane guarantees | It does not guarantee |
| --- | --- |
| Every source an agent receives, including chunks, embeddings and memories derived from other sources, was readable for that agent, user, purpose and date when it was served (R-4.2a) | That the answer built from those sources is correct |
| Every refusal names its reason and an owner who can fix it | That the governed corpus is complete |
| Every decision is logged with the resource version it was made on | That the model reasons well over what it receives |
| A withdrawn or superseded source stops being served at the next decision, and an action resting on it is refused (R-6.4) | That a model forgets what is already in its weights (section 8) |

Governance raises the floor of trust. It does not raise the ceiling of capability.

## 2. Prerequisites

An implementation MUST NOT claim any conformance level unless these hold. Each one is a plain question an architect can answer yes or no.

| ID | Prerequisite | Why |
| --- | --- | --- |
| P1 | Every agent has its own identity at the identity provider (no shared service accounts) | The gate decides per agent; a shared account makes every agent the same agent |
| P2 | User identity reaches the gate as a signed claim (OIDC/OAuth 2.1 token or equivalent) | Hard case HC-09: roles in a prompt are not identity |
| P3 | The metadata store supports transactions and a monotonically increasing epoch | Decisions are fenced by version and epoch (R-5.2) |
| P4 | Clocks are synchronised and all times are held in UTC | Expiry and validity periods are date comparisons |
| P5 | The decision log is append-only and kept apart from the systems it audits | The log is the evidence |
| P6 | Every governed asset has a named owner, and every concept a named steward | Refusals route to a person |
| P7 | Agents cannot reach governed stores except through the gate (network egress control on connectors) | Otherwise the gate is advisory |
| P8 | Local model servers are not exposed without an enforcement point in front of them | e.g. Ollama's API has no built-in authentication; bind to loopback and put the PEP in front |

## 3. Records

Schemas are in `schemas/` (JSON Schema 2020-12).

- **R-3.1** An Asset record MUST carry `state`, `version`, `purposes`, `classification` and `owner` (`asset.schema.json`). *Tested by schema validation.*
- **R-3.2** User and agent identity MUST come from verified claims carried by the transport, never from request arguments or prompt text. A binding MUST NOT expose an identity argument to the model. *Cases: HC-09, MCP check "no identity argument".*
- **R-3.3** A model is an Asset of type `model` with a `model_profile` (`model_profile.schema.json`). No new ontology class is needed.
- **R-3.4** Classification levels are ordered Public < Internal < Confidential < Restricted.

## 4. The read decision

### 4.1 Trust states

There are five states: Uncertified (the entry state), Certified, Expiring, Superseded and Blocked. Only Certified and Expiring are readable.

- **R-4.1** When a certification's expiry date passes, the effective state MUST become Uncertified (not Blocked), with a `lapse_reason`. *Case: EX-01.*
- **R-4.2** A derived item (chunk, embedding, memory, feature) MUST take the worst effective state of itself and its sources, in the order Blocked, Uncertified, Superseded (worst first). An as-of read of a Superseded version (R-4.4b) therefore never unlocks an item that also has an Uncertified or Blocked source. *Cases: HC-04, HC-10, LN-13, LN-14, LN-14b, LN-15 (finding F-07).*
- **R-4.2a** A derived item MUST be at least as restricted as its strictest source on every control, not only trust state: legal hold if any source is held; the highest classification; only the purposes every source allows; only the jurisdictions, agent roles and user roles every restricting source allows; the latest `valid_from` and the earliest `valid_to`; the worst freshness; every evidence type; and every concept, contested if any is. The item's own labels can narrow this further but never widen it. *Cases: LN-01 to LN-10 (finding F-04).*
- **R-4.2b** Sources MUST be followed for at least five hops. A source that cannot be found, or a chain longer than the hops followed, MUST make the derived item Uncertified (fail closed, I3). *Cases: LN-11, LN-11b, LN-12.*
- **R-4.3** Legal hold is a flag, not a state, and MUST refuse reads whatever the state. *Case: EX-03.*
- **R-4.3a** Absent or null claims MUST be treated as an unknown user with the lowest clearance; the decision still records every failed check. *Case: HC-09 (finding F-01).*
- **R-4.4** Freshness (Fresh, Aging, Stale) is separate from trust state. A Stale asset MUST be refused for a time-sensitive purpose and MAY be served with a warning otherwise. *Cases: HC-05, HC-05b.*
- **R-4.4a** An asset with `valid_from`/`valid_to` MUST be refused when the question's date (`as_of`, default today) falls outside that period. *Cases: EX-08, EX-08b.*
- **R-4.4b** A Superseded version MUST be readable for an explicit `as_of` date inside its own validity period, with the warning `HISTORICAL_VERSION`. Blocked, Uncertified and current questions are unaffected. *Cases: EX-21 to EX-21d (finding F-02).*

### 4.2 Checks and their order

The gate evaluates these checks. Every failed check MUST be logged. The **primary reason** is the first failed check in this order.

| # | Reason code | Fails when | Cases |
| --- | --- | --- | --- |
| 1 | GATE_UNAVAILABLE | Policy store or bundle unavailable or expired (fail closed) | HC-12, EX-13 |
| 2 | CONTEXT_UNVERIFIED | Claims missing, untrusted issuer, wrong audience, expired or unsigned | HC-09, EX-10, EX-16, EX-17 |
| 3 | AGENT_NOT_CERTIFIED | The agent's own card is not Certified or Expiring, or has lapsed | EX-04 |
| 4 | UNKNOWN_ASSET | No record for the asset | EX-22 |
| 5 | LEGAL_HOLD | Asset is on legal hold | EX-03 |
| 6 | NOT_READABLE_STATE | Effective state not readable (R-4.1, R-4.2, R-4.4b) | HC-03, HC-04, HC-10, EX-01, EX-02 |
| 7 | OUT_OF_VALIDITY | Question date outside the asset's validity period | EX-08 |
| 8 | PURPOSE_NOT_ALLOWED | Purpose not on the asset policy, not on the agent card, or data subject's jurisdiction not covered | HC-01, EX-09, EX-18 |
| 9 | AGENT_NOT_ALLOWED | Agent role not among the asset's allowed agent roles | EX-23 |
| 10 | USER_NOT_ALLOWED | User role not allowed, or classification above the user's clearance | HC-07 |
| 11 | CLEARANCE_INSUFFICIENT | Classification above the agent's clearance | EX-19 |
| 12 | STALE_FOR_PURPOSE | Stale and the purpose is time-sensitive | HC-05 |
| 13 | CONCEPT_CONTESTED | Concept contested and the purpose merges definitions or is high-risk | EX-06 |
| 14 | EVIDENCE_TYPE_NOT_ALLOWED | (v0.2) Evidence type not allowed for the purpose | FX-02, FX-02c |
| 15 | OFFICIAL_SOURCE_CONFLICT | (v0.2.2) The asset claims to be the official source of a concept in a scope, another readable asset claims the same, the concept does not name which is official for that scope, and the concept is not marked Contested | OS-01, OS-02 |

- **R-4.5** The primary reason MUST be the minimum-index failed check. *Case: EX-07.*
- **R-4.6** Effective authority is the intersection of agent, user, resource policy, purpose and context. Delegation MUST only narrow (subset of assets, purposes, actions; no later expiry). *Case: HC-08.*
- **R-4.7** For a contested concept, a single-scope answer MAY be served with the warning `CONTESTED`; merged figures and high-risk purposes MUST be refused. *Cases: EX-05, EX-06.*
- **R-4.8** A refused Superseded asset SHOULD return its successor only if the successor is itself readable; otherwise there MUST be no silent fallback. *Cases: HC-04, EX-02.*
- **R-4.4c** The date for an as-of read MUST state where it came from (`as_of_source`): `record` (a governed field, such as a claim's filing date), `user` (stated by the person) or `model` (inferred by the model from the question). Where a governed record holds the date, the enforcement point MUST take it from that record. A `model` date MUST NOT unlock a Superseded version. The decision logs the date and its source. A request with no source is accepted for compatibility with v0.2 and logged as unstated; Level 2 conformance requires the source. *Cases: AS-01 to AS-03 (O-02, raised by Bharat Patel).*
- **R-4.10** Exactly one asset is the official source of a concept within a scope. An asset that claims to be (`official_for`, `scope`) while another readable asset claims the same is refused with `OFFICIAL_SOURCE_CONFLICT`, unless the concept names which asset is official for that scope (`official`) or the concept is marked Contested, in which case R-4.7 applies. Superseded or otherwise unreadable claimants do not count. *Cases: OS-01 to OS-05 (finding F-10, raised by Ahmad A.).*
- **R-4.9** Warnings: EXPIRING_SOON, FRESHNESS_AGING, FRESHNESS_STALE, CONTESTED, HISTORICAL_VERSION. Warnings MUST NOT change the outcome. *Cases: HC-02, HC-05b, EX-05, EX-21.*

### 4.3 Decision record

A decision MUST validate against `decision.schema.json` and carry: decision id, asset id, outcome, primary reason, all failed checks, warnings, effective state, resource version, owner, readable successor, epoch, agent, user, purpose and time.

## 5. Enforcement

- **R-5.1** Deployment modes: *decide-only* (shadow; nothing blocked, everything logged), *proxy* (the PEP serves content only after ALLOW) and *verify-at-use* (the consumer re-checks a cached decision before use). Proxy or verify-at-use is REQUIRED for Level 2.
- **R-5.2** Content MUST be served only for the resource version and epoch that the decision was made on; otherwise `STALE_DECISION`. *Cases: HC-06, EX-11.*
- **R-5.3** If the policy store is unreachable the gate MUST fail closed. Edge sites MAY use a signed policy bundle with an expiry; an expired or unsigned bundle MUST fail closed. *Cases: HC-12, EX-13, EX-13b.*
- **R-5.2a** Every change to governance metadata MUST advance the policy epoch: state, legal hold, classification, purposes, validity dates, jurisdictions, roles, freshness, evidence type, lineage, concept, official source, owner and version. Only fields that cannot change a decision (title, description, display name, notes) are exempt; a field not known to be descriptive counts as governance. Cached decisions, cached answers and held content are fenced by the epoch (R-5.2, R-12.1), so this rule is what makes them expire. `mfea/store.py` is a reference store. *Cases: ST-01 to ST-04 (finding F-08, raised by Vadim Nareyko).*
- **R-5.5** The metadata store MUST keep the metadata as it stood at each epoch (or enough history to rebuild it), so that any logged decision can be replayed exactly as it was made. *Case: RP-01 (suggested by Closeaim Software Solutions).*
- **R-5.4** Break-glass access MUST be a named role, time-boxed to at most 4 hours, and logged as such. *Untested in v0.1.*

## 6. Governed actions

- **R-6.1** An action MUST be declared (preconditions, effect, reversibility, required autonomy tier) before any agent may take it. *Case: EX-14.*
- **R-6.2** An agent below the required tier, or an amount above the action's auto-limit, MUST yield `NEEDS_CONFIRMATION`. *Cases: HC-11, EX-20, EX-20b.*
- **R-6.3** A state-changing action MUST carry an idempotency key. *Cases: EX-15, EX-15b.*
- **R-6.4** An action that rests on earlier reads MUST name the decisions it rests on, and each source MUST be re-checked just before the action takes effect: the source still exists, its version and the policy epoch still match the decision, and it is still readable. Otherwise the action is refused with `STALE_SOURCE`. An action declared with `requires_sources` and given none MUST be refused the same way. This check runs after R-6.1 to R-6.3. *Cases: AC-01 to AC-05 (finding F-05).*

## 7. Protocol binding: MCP

The reference binding (`mcp_server/`) exposes four tools:

| Tool | Input | Output |
| --- | --- | --- |
| `mfea_find` | concept | candidate assets with state, version, owner; **no content** |
| `mfea_read` | asset ids, purpose, optional `as_of` | one decision per asset; a context packet with content **only on ALLOW** (or in shadow mode) |
| `mfea_explain` | decision id | all failed checks, owner who can fix it, readable successor |
| `mfea_act` | action id, params, optional `based_on` (decision ids of the reads it rests on) | ALLOW, NEEDS_CONFIRMATION or a refusal code, including STALE_SOURCE (R-6.4) |

- **R-7.1** A remote MCP binding MUST act as an OAuth 2.1 resource server and MUST publish Protected Resource Metadata (RFC 9728), as the MCP authorization specification (2026-07-28) requires of protected servers. Authorization is optional in MCP generally; it is REQUIRED for an MFEA binding.
- **R-7.2** The tool schemas MUST NOT contain an identity argument (R-3.2). *MCP check.*
- **R-7.3** Every call MUST produce a decision-log line. *MCP check.*
- **R-7.4** The context packet (`context_packet.schema.json`) carries the definition in scope, state, warnings, owner, decision id and a citation `asset@version`, so the answer can cite what it used.

## 8. Models: training, serving and the parametric limit

- **R-8.1** `training` and `fine_tuning` are purposes. A model's training sources MUST each allow that purpose. *Cases: EX-12, EX-12b.*
- **R-8.2** A model's classification MUST be at least the highest classification of its training sources: classification only rises. A model trained on Restricted data is served only to users and agents cleared for Restricted. *Case: EX-12c.*
- **R-8.3** A model MUST pass its registered evaluation before release (`MODEL_NOT_EVALUATED`).
- **R-8.4** Facts that change belong in governed retrieval; skills and style belong in weights. Implementations SHOULD NOT fine-tune on facts that can be superseded.
- **R-8.5** Parametric limit. The gate controls what a model *receives*; it cannot withdraw what a model *already knows*. When a source is Blocked or Superseded, every model trained on it MUST be flagged for review, and the context packet's absence MUST NOT be read as the model not knowing. *Shown by `domain_study/` arm E; untested as a conformance case.*

## 9. Conformance levels

| Level | Name | Must pass | Evidence |
| --- | --- | --- | --- |
| L1 | Decide | P1 to P6; all read cases (R-3 to R-4) in shadow mode; decision log | `conformance/run.py` report; shadow report on real logs |
| L2 | Enforce | L1 + P7, P8; R-5.1 to R-5.3; R-7 if MCP is used | Enforcement cases + MCP checks + a fail-closed drill |
| L3 | Assure | L2 + R-6, R-8; measurement per the analysis plan; blind review sample | Pre-registered study report |

A claim of conformance MUST name the level, the suite version and the commit hash, and publish the report.

## 10. Mapping to existing catalogs (mirror, don't migrate)

The control plane reads metadata from the catalog an organisation already has. It needs five capabilities; any catalog that offers them by API can be the source of record.

| Capability class | Needed for | Typical source |
| --- | --- | --- |
| C1 Asset inventory with owner | R-3.1, P6 | catalog asset/entry with owner or steward field |
| C2 Business glossary with steward | concepts, R-4.7 | glossary term, with a custom attribute for `contested` |
| C3 Certification/endorsement with date | R-4.1 | endorsement or certification status plus a custom expiry attribute |
| C4 Classification labels | R-3.4 | sensitivity/classification label or tag |
| C5 Lineage | R-4.2, R-8.1 | lineage edges, or `derived_from` written at indexing time |

Most catalogs have C1, C2, C4 and some form of C3 and C5. Certification **expiry**, **purpose lists** and **contested** flags are usually missing and are added as custom attributes. The adapter pattern is in `adapters/`.

## 11. Changes found by testing this specification

| ID | How found | Change |
| --- | --- | --- |
| F-01 | Two implementations disagreed on HC-09 | R-4.3a: null claims mean an unknown user; all checks still logged |
| F-02 | H6 mechanism study: every historical tax question refused | R-4.4b: as-of reads of Superseded versions inside their validity period |
| F-03 | Mutation run: 4 of 25 seeded faults survived | Cases EX-17 to EX-20b added; HC-11 had been passing for the wrong reason |
| F-04 | Public review (Vadim Nareyko): a chunk of a contract on legal hold was served. Testing every control showed the same gap for classification, purpose, validity, jurisdiction, agent and user roles, freshness, evidence type and contested concepts; lineage past five hops was not checked | R-4.2a, R-4.2b; cases LN-01 to LN-12, LN-04c; mutants M34 to M45 |
| F-05 | Public review (Kaushal Khodifad): a source retired between the read and the action did not stop the action. R-12.1 required the re-check, but no contract enforced it | R-6.4; `STALE_SOURCE`; `mfea_act` takes `based_on`; cases AC-01 to AC-05; mutants M46 to M48 |
| F-06 | Testing the F-04 fix on random lineage: the Rego policy raised an evaluation error when a derived item had two unreadable sources in different states | Rego reports one state deterministically; case LN-13; `tools/rego_differential.py` |
| F-07 | Random Rego-vs-Python comparison while testing F-04: "worst state" had no defined order. A Superseded item built on a Blocked source could be read by an as-of question, because the item's own state hid the source's | R-4.2 now orders states (Blocked, Uncertified, Superseded); cases LN-14, LN-14b, LN-15; mutant M49 |
| F-08 | Public review (Vadim Nareyko): an answer cached before a legal hold could be served after it. Cached decisions were fenced by version and epoch, but nothing required a hold, or any governance change, to move the epoch | R-5.2a; reference store `mfea/store.py`; cases ST-01 to ST-04; mutants M59, M60 |
| F-09 | Public review (Actaclad): held content could be reused for a new answer, or handed to another agent, without a re-check; R-12.1 covered only actions | R-12.1a; `check_reuse`; cases RU-01 to RU-06; mutants M55 to M58 |
| F-10 | Public review (Ahmad A.): two current documents both declared official for the same rule were both served. "One official source per concept and scope" was stated in the paper but not modelled in the kit | R-4.10; `OFFICIAL_SOURCE_CONFLICT`; cases OS-01 to OS-05; mutants M50 to M53 |

Findings are recorded in `FINDINGS.md` with their reporters. How to report one: `CONTRIBUTING.md`.

## 12. Invariants, versioning and extensions (v0.2)

### 12.0 Invariants

These hold in every version. A revision that breaks one is not a version of MFEA; it is a different specification.

| ID | Invariant |
| --- | --- |
| I1 | Governance state is held outside the content and checked before any effect: a read, an action, a delegation, or a change to an agent or model |
| I2 | Trust is one of a finite set of states and expires unless renewed; nothing is trusted by default, by inheritance from a model, or by being generated |
| I3 | When the decision cannot be made, the answer is no (fail closed) |
| I4 | Every refusal carries a machine-readable reason and an owner who can fix it |
| I5 | Every decision is logged with the resource version and epoch it was made on |
| I6 | Authority only narrows when it is delegated |
| I7 | Nobody certifies their own work |
| I8 | Meaning (CORES) and control (IOCPL) stay separate records |
| I9 | Evidence type never upgrades itself: simulated, synthetic or inferred content becomes an official source only by human ratification |
| I10 | Extensions are additive: a later version never changes the outcome or primary reason of an earlier version's case |

### 12.1 Versioning rule

- **R-12.0** Versions follow semantic versioning. A minor version (0.x → 0.y, 1.x → 1.y) may add checks, reason codes, warnings, record fields and case types. A major version may add trust states or change a contract, and must keep I1 to I10.
- **R-12.0a** A new check is appended at the end of the check order, never inserted (I10). Absent new fields default to the value that passes. *Tested by: every v0.1 case passes unchanged on the v0.2 gate; mutant M33 (insertion) is caught by FX-02c.*
- **R-12.0b** A claim of conformance names the specification version; a v0.1 implementation stays conforming to v0.1.

### 12.2 v0.2 extensions

- **R-12.1 Content lease.** An ALLOW carries `lease_expires_epoch`. Content held in a context beyond its lease, or after the asset's version or epoch changed, MUST be re-checked before an action uses it (`LEASE_EXPIRED`, `STALE_DECISION`). *Cases: FX-03 to FX-03c.*
- **R-12.1a Reuse and handoff.** The same re-check applies before held content is used again in any way: in a new answer, an action, or a handoff to another agent. Content passed on without its decision MUST be refused (`NO_DECISION`). In a handoff, the receiving agent MUST obtain its own decision for its own identity, purpose and user; it never inherits the sender's access (I6). *Cases: RU-01 to RU-06 (finding F-09, raised by Actaclad).*
- **R-12.2 Evidence type.** An asset MAY carry `evidence_type` (observed, declared, inferred, simulated, synthetic; default observed). A purpose MAY list `allowed_evidence`; an asset outside it MUST be refused (`EVIDENCE_TYPE_NOT_ALLOWED`, check 14). *Cases: FX-02 to FX-02c.*
- **R-12.3 Self-modification.** An agent card MAY carry `certified_definition_hash` (a hash of its prompt, tools, model and memory schema). When the runtime's attested hash differs, the agent's effective state MUST be Uncertified. *Cases: FX-01, FX-01b.*
- **R-12.4 Delegation chain.** For a chain of spawned or delegated agents, every hop MUST narrow (R-4.6) and the depth MUST NOT exceed the root grant's limit (`DELEGATION_TOO_DEEP`). The composition is owned by the orchestrator's owner. *Cases: FX-04 to FX-04c.*
- **R-12.5 Horizon cases.** Cases HZ-01 to HZ-04 (foreign issuer, stale sensor feed before actuation, a learning model's failed re-evaluation, a memory of a superseded source) are decided by v0.1 mechanisms. HZ-02 assumes freshness for streams is computed in seconds; that computation is *specified, not built*.
- **R-12.6 Cryptographic agility.** Signed claims and bundles MUST name their algorithm, and verifiers MUST accept a configured list, so algorithms can be replaced without changing the specification.

### 12.2b v0.2.2 changes

v0.2.2 adds R-4.4c, R-4.10, R-5.2a, R-5.5 and R-12.1a. The new read check, `OFFICIAL_SOURCE_CONFLICT`, is appended as check 15 (R-12.0a), and it fires only on assets that use the new `official_for` field, so every earlier case keeps its outcome and primary reason. R-4.4c changes behaviour only when a request states `as_of_source: model`. Open problem O-02 (raised by Bharat Patel) is closed by R-4.4c.

### 12.2a v0.2.1 changes

v0.2.1 adds R-4.2a, R-4.2b and R-6.4. No read check, reason code or check position changes, so R-12.0a holds: every v0.1 and v0.2 case passes unchanged. `STALE_SOURCE` is a new action result, returned only after every v0.2 action check passes.

### 12.3 Assumptions

`ASSUMPTIONS.md` names the ten assumptions this version rests on, the signpost for each, and the pre-committed response. When a signpost fires, the specification is revised as stated there within 90 days.
