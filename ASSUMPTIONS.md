# Assumption register (v0.2, 2026-12-23)

MFEA does not predict how enterprise AI will develop. It names what the current specification assumes, how anyone can tell when an assumption is failing, and what the specification will do when it does. Open an issue against any line you think is wrong.

**Horizon** (not dates): *Emerging* = already in production somewhere; *Developing* = feasible, uneven adoption; *Exploratory* = plausible, highly uncertain. **Status**: Built (in the kit, tested), Specified (in SPEC, not built), Open (no answer yet).

| ID | The specification assumes | Pressure that would break it | Horizon | Signpost (measurable from the decision log or the register) | Pre-committed response | Status |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | A read is a discrete event the gate can intercept | Long contexts and long sessions: one read, many uses | Emerging | Share of actions taken on content held longer than its lease | Content lease (R-12.1): held content must be re-checked before use | Built |
| A2 | Content has a stable identity and version | Answers assembled from fragments; event streams | Emerging | Share of reads that are derived items or stream events | Derived items take the worst source state and the strictest source controls (R-4.2, R-4.2a, built in v0.2.1); streams certify schema and pipeline, with per-class freshness in seconds | Specified |
| A3 | A named person declares governance state | Classifiers infer state reliably | Developing | Steward hours per asset; share of assets with automated proposals accepted unchanged | Certification stays an act of accountability, not classification; low-risk assets move to certification by exception with blind sampling, if H4 agreement holds | Specified |
| A4 | An agent is a stable component with one owner | Orchestrators compose specialists at runtime | Emerging | Share of decisions made for agents not individually registered | Delegation chain: every hop narrows, depth is bounded, the composition is owned by the orchestrator's owner (R-12.4) | Built |
| A5 | An agent's definition and model stay fixed between certifications | Self-modifying prompts and tools; continuous learning | Developing | Share of decisions where the running definition hash differs from the certified one | Definition-hash check (R-12.3); learning is a purpose and a model release (R-8) | Built |
| A6 | One organisation is the governing authority | Agent-to-agent work across companies (A2A v1.0, March 2026) | Emerging | Share of requests from foreign issuers | Untrusted issuers refused (built). Foreign agent cards, portable signed claims and classification mapping with default deny | Specified; mutual recognition is Open |
| A7 | Content an agent uses is mostly observed or declared fact | Synthetic data, simulations and forecasts | Emerging | Share of assets with evidence type simulated, synthetic or inferred | Evidence-type check (R-12.2); evidence type never upgrades itself without human ratification | Built |
| A8 | Effects are digital and reversible within a business process | Payments, physical actuation | Developing | Share of actions with irreversible effects | Action tiers and auto-limits (built); physical actions need a local fail-safe that does not depend on the gate | Specified |
| A9 | The gate is reachable | Edge and offline devices | Emerging | Share of decisions made from bundles | Signed, expiring bundles that fail closed (built); log sync and conflict rules | Built (bundles); Specified (sync) |
| A10 | Human review keeps pace with agent volume | Agent request rates outgrow stewards | Developing | Approval latency against request rate; human minutes per decision | Tiered oversight: humans decide high-risk items, sampled review elsewhere. Changes a principle, so it needs evidence first | Open |

**Not registered:** quantum computing, neuromorphic hardware and general intelligence. They change nothing in the specification that can be stated testably today, except that signing algorithms must be replaceable (R-12.6).

**Open problem, named:** aggregate inference by many agents, each reading only what it is allowed, that together reveal something none of them may see. A per-read gate cannot detect this. It needs purpose-level limits on combination; no answer is claimed here.

**Pre-commitment.** When a signpost crosses the threshold named at registration for a site, or when two independent organisations report the same failure, the specification is revised as stated above. The revision and this register's updated status are published within 90 days, as a new version on the same record.
