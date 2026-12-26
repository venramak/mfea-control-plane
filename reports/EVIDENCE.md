# Evidence report, kit v0.2.2 (2026-12-26)

What this report can and cannot show. Everything here was produced by running the kit on synthetic fixtures. It shows that the specification is precise enough to implement twice, that the test suite catches seeded faults, that the measurement code gives honest intervals, and which failure modes each control can reach. **It contains no field data and is not evidence that MFEA reduces harm in a real organisation.** That needs the pre-registered pilot and an outside replication.

| # | Claim tested | Method | Result | File |
| --- | --- | --- | --- | --- |
| E1 | The read decision is specified precisely enough to implement | Two implementations (Python, OPA/Rego v1), written separately; 67 read cases compare outcome, primary reason and the full ordered list of failed checks; plus 1,200 random lineage-heavy decisions (`tools/rego_differential.py`) | Agree on 67/67, and on 1,200/1,200 random decisions for each of two seeds; first run disagreed on HC-09 (F-01); the random runs found an evaluation error in Rego v0.2 (F-06) and an undefined "worst state" order (F-07) | `conformance.json`, `rego_differential.json` |
| E2 | The cases test the rules, not just the happy path | 61 seeded faults (mutants), one rule broken in each, including the reference store | 61/61 caught (27 in v0.1, 6 for v0.2, 16 for v0.2.1, 12 for v0.2.2); first run caught 21/25, and HC-11 had passed for the wrong reason (F-03); the first v0.2.1 run left one survivor (start date not inherited), closed by LN-04c | `mutation.json`, `mutation_suite_v1.json` |
| E3 | The core ontology answers its competency questions | 15 SQL queries over a 16-table relational schema and a synthetic sample | 15/15 answered; every table needed by at least one query | `competency.json` |
| E4 | The MCP binding enforces the decision end to end | Real MCP client over the in-process transport; 12 checks | 12/12, including: no identity argument in any tool schema; refused reads return no content; an action resting on a source retired after the read is refused | `mcp_test.json` |
| E5 | The H1 interval is honest when reads cluster by asset | 60 synthetic studies with a planted gap | Cluster bootstrap covered the planted value in 90% of studies, Wilson in 43% | `harness_calibration.json` |
| E6 | Which failures each control reaches (H6 mechanism) | Five arms, fixed stand-in model, 25 synthetic tax questions | Unsafe-source rate A 0.68, B 0.60, C 0.00; disclosures A 2, B 0, C 0, E 2 (from weights) | `h6_mechanism_study.json` |
| E8 | Extensions do not change earlier decisions (I10) | All 45 v0.1, 15 v0.2 and 25 v0.2.1 cases rerun on the v0.2.2 gate; a mutant that inserts a new check early instead of appending it | 85/85 unchanged; the insertion mutant is caught | `conformance.json`, `mutation.json` |
| E9 | Existing mechanisms already decide some future cases | Four horizon cases written before running: foreign A2A issuer, stale sensor before actuation, failed re-evaluation of a learning model, memory of a superseded source | All four decided correctly with no new code; HZ-02 assumes stream freshness is computed in seconds, which is not built | `conformance.json` |
| E10 | Independent ports agree beyond the fixed cases | JavaScript port (demo) runs all 104 cases and is compared with Python on 15,000 random decisions, now with random lineage, jurisdictions, roles, validity dates, official sources and date sources; a TypeScript port built separately in Lovable runs the 60 v0.2 cases | 104/104 (JavaScript), 60/60 (TypeScript, not yet updated); 0 mismatched fields; all 15 refusal reasons exercised. All ports share one author, so this shows the spec reads one way, not independent replication | `differential.json` |
| E7 | A catalog export can feed the gate without migration | CSV adapter, schema-validated, then decided | 6/6 rows mapped; decisions as expected | `../examples/registry_from_csv.json` |

## Findings that changed the specification

- **F-01.** With claims missing, the Python gate logged USER_NOT_ALLOWED and the Rego gate did not. The spec was silent. New rule R-4.3a.
- **F-02.** The gate refused every as-of question about a past tax year, because Superseded blocked reads even for the period that version governed. New rule R-4.4b with four cases.
- **F-03.** Four seeded faults survived the first suite: audience not checked, agent purpose not checked, agent clearance not checked, auto-limit ignored. Five cases added.
- **F-04** (public review, Vadim Nareyko). Derived items inherited only their source's trust state, not its legal hold, classification, purposes, dates, jurisdictions, roles, freshness, evidence type or contested concepts; lineage past five hops was unchecked. New rules R-4.2a and R-4.2b, 13 cases.
- **F-05** (public review, Kaushal Khodifad). An action did not re-check the sources it rested on. New rule R-6.4, five cases.
- **F-06.** Rego raised an evaluation error on a derived item with two unreadable sources in different states. One case and a random Rego-vs-Python tool.
- **F-08** (public review, Vadim Nareyko). Nothing required a legal hold, or any governance change, to move the epoch that fences cached decisions and answers. R-5.2a, reference store, four cases.
- **F-09** (public review, Actaclad). Held content could be reused for a new answer, or handed to another agent, without a re-check. R-12.1a, six cases.
- **F-10** (public review, Ahmad A.). Two documents both declared official for one rule were both served. R-4.10, a fifteenth reason code, five cases.
- **O-02** (public review, Bharat Patel), closed: the date for a past-period question now states its source, and a model-inferred date never unlocks an old version. R-4.4c, three cases.
- **S-02** (public review, Closeaim Software Solutions): decisions can be replayed at their own epoch. R-5.5, one case.
- **F-07.** "Worst state" had no order, so a Superseded item built on a Blocked source could be read by an as-of question. R-4.2 now orders the states; three cases.

Running the work found three defects that about a dozen review passes over the text had missed. Publishing it let outside readers find five more within three days, and fixing two of those surfaced two further defects of the kit's own. The tests and seeded faults could not have found them, because they test only rules that are written down. That is the argument for publishing a runnable kit and inviting people to break it. The full record is in `FINDINGS.md`.

## Honest limits

1. All implementations have one author. Agreement shows the spec can be read one way; it is not independent replication. A third implementation by someone else is the next test.
2. In E6, C's perfect score is partly built in: the corpus contains exactly the failure modes the gate checks, and the stand-in reader never misreads. It shows the mechanism, not the size of the effect with an LLM.
3. The synthetic logs in E5 are generated by the same author who wrote the analysis. They test the code, not the world.
4. Break-glass (R-5.4) and parametric-knowledge review (R-8.5) have no conformance cases yet.
5. Horizon cases test that the design decides future situations the way the specification says. They do not show that those situations will arrive, or when.
