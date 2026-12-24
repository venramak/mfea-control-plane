# Findings

Every gap found in the specification or the kit, who found it, how serious it was, and what changed. Most projects hide their bugs. This one lists them, because a specification is only as trustworthy as the record of how it was tested.

To report a new one, see `CONTRIBUTING.md`. Severity is judged against the guarantee in `SPEC.md` section 1:

- **High**: the gate could serve something it must refuse (a leak or an unsafe source).
- **Medium**: the gate refused or crashed where it should have decided correctly, or a rule existed only in prose.
- **Low**: the test suite missed something, but the gate behaved correctly.

| ID | Found | By | How | Severity | What was wrong | Fixed in |
| --- | --- | --- | --- | --- | --- | --- |
| F-01 | 2026-12 | Kit author | Two implementations disagreed on case HC-09 | Medium | With claims missing, Python logged `USER_NOT_ALLOWED` and Rego did not. The spec was silent | v0.1 (R-4.3a) |
| F-02 | 2026-12 | Kit author | Mechanism study (H6) | Medium | The gate refused every question about a past period, because a Superseded rule was unreadable even for the period it governed | v0.1 (R-4.4b) |
| F-03 | 2026-12 | Kit author | Mutation test: 4 of 25 seeded faults survived | Low | Audience, agent purpose, agent clearance and auto-limit were not tested; HC-11 passed for the wrong reason | v0.1 (EX-17 to EX-20b) |
| F-04 | 2026-12-24 | **Vadim Nareyko** (public review, LinkedIn) | Asked what stops an agent reading chunks of a contract on legal hold | **High** | A derived item (chunk, embedding, memory) inherited only its source's trust state. Testing every control showed the same gap for legal hold, classification, purpose, validity dates, jurisdiction, agent and user roles, freshness, evidence type and contested concepts. A chunk of a Restricted document could reach a user not cleared for it. Lineage past five hops was not checked and let items through | v0.2.1 (R-4.2a, R-4.2b; LN-01 to LN-12) |
| F-05 | 2026-12-24 | **Kaushal Khodifad** (public review, LinkedIn) | Proposed the case: a document is current at the read, retired before the action | **High** | An action did not re-check the sources it rested on. R-12.1 required the re-check in prose, but no contract enforced it | v0.2.1 (R-6.4, `STALE_SOURCE`; AC-01 to AC-05) |
| F-06 | 2026-12-24 | Kit author, while testing the F-04 fix | Random Rego-vs-Python comparison on lineage | Medium | The Rego policy raised an evaluation error when a derived item had two unreadable sources in different states | v0.2.1 (LN-13; `tools/rego_differential.py`) |
| F-07 | 2026-12-24 | Kit author, while testing the F-04 fix | The same random comparison: the two gates reported different states for one item, and only one allowed it | **High** | "Worst state" had no defined order. A Superseded item built on a Blocked source could be read by a question about its own period, because its own Superseded state hid the source's Blocked state | v0.2.1 (R-4.2 orders states; LN-14, LN-14b, LN-15; M49) |

## Study design

| ID | Found | By | What was missing | Changed in |
| --- | --- | --- | --- | --- |
| S-01 | 2026-12-24 | **Afzal Hussain** (public review, LinkedIn) | The study measured harm from what the gate let through, but not harm from wrongly blocking the right document (over-blocking) | v0.2.1 (H7, analysis plan A3a, rubric question) |

## Open problems raised in review

Not defects: limits of the model that reviewers named. They are listed in `CONTRIBUTING.md` as open problems.

| ID | Raised | By | The limit |
| --- | --- | --- | --- |
| O-01 | 2026-12-24 | **Rafael Amar** (public review, LinkedIn) | An approved exception that lives in a team's practice and never reaches a document is invisible to the gate, which checks only what is recorded |

## What the pattern says

F-04 and F-05 are the same kind of gap, and F-07 is a close relative. The invariant was right ("governance state is checked before any effect", I1), but the detailed rules didn't carry it across every boundary: from a document to its chunks, and from a read to the action that follows. Tests and seeded faults can only check rules that are written down, so neither could catch a rule nobody wrote. It took people who build retrieval systems, thinking about how they actually work. Fixing F-04 then pushed random tests into lineage, which is how F-06 and F-07 surfaced: one outside question led to three more defects.

New gaps are most likely at other boundaries of the same kind. Good places to look: agent-written memory, summaries of several sources, tool outputs fed back into context, caches, and hand-offs between agents.
