# Changelog

All changes to the specification and the kit. Versions follow `SPEC.md` section 12.1: a minor version adds rules, checks or cases and never changes the outcome or primary reason of an earlier version's case.

## v0.2.1 (2026-12-24)

Fixes four gaps, two of them reported in public review of the whitepaper in its first two days. Thank you to **Vadim Nareyko**, **Kaushal Khodifad** and **Afzal Hussain**.

### Fixed
- **Derived items inherit every control of their sources (F-04, reported by Vadim Nareyko).** A chunk, embedding or memory is now at least as restricted as its strictest source on every control: legal hold, classification, purposes, validity dates, jurisdictions, agent and user roles, freshness, evidence type and contested concepts (R-4.2a). Before, it inherited only the trust state, so a chunk of a contract on legal hold, or of a Restricted document, could be served.
- **Broken or over-long lineage fails closed (F-04).** A missing source, or a chain longer than five hops, makes the item Uncertified (R-4.2b). Before, items more than five hops from a blocked source were allowed.
- **Actions re-check their sources just before effect (F-05, reported by Kaushal Khodifad).** An action names the decisions it rests on; each source must still exist, match the version and policy epoch of the decision, and be readable, or the action is refused with `STALE_SOURCE` (R-6.4). The MCP tool `mfea_act` takes `based_on`.
- **Rego no longer errors on a derived item with two unreadable sources (F-06).**
- **"Worst state" has a defined order (F-07).** Blocked, then Uncertified, then Superseded. Before, a Superseded item built on a Blocked source could be read by a question about its own period.

### Added
- 25 conformance cases (LN-01 to LN-15, AC-01 to AC-05, and controls): 85 in all, 59 read cases checked on Python and Rego.
- 16 seeded faults (M34 to M49): 49 in all, all caught.
- `tools/rego_differential.py`: Rego vs Python on random lineage-heavy requests (1,200 decisions per seed, 0 mismatches on two seeds).
- The random Python vs JavaScript comparison now generates lineage, jurisdictions, roles and validity dates.
- Study: H7, wrongful refusals (over-blocking), with a new rubric question and analysis rule (S-01, suggested by Afzal Hussain).
- Contributor process: `CONTRIBUTING.md`, `FINDINGS.md`, `GOVERNANCE.md`, `SECURITY.md`, issue forms for gap reports and test cases.

### Unchanged
- All 45 v0.1 cases and all 15 v0.2 cases pass with the same outcome and primary reason. No read check, reason code or check position changed.
- The mechanism study (H6) gives the same results.

## v0.2 (2026-12-23)

Ten invariants and an assumption register; content leases, evidence type, self-modification and delegation-chain extensions; horizon cases; JavaScript port and demo. 60 cases, 33 seeded faults.

## v0.1 (2026-12-22)

First release: specification, Python and Rego gates, 45 cases, MCP binding, competency questions, measurement harness, pre-registration template. Findings F-01 to F-03.
