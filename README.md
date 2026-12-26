# MFEA Control Plane Kit v0.2.2

**An open specification and a runnable kit for one decision: may this AI agent, acting for this user, use this data, for this purpose, now?**

Most enterprise AI failures in production are not model failures. The agent answered from last year's policy, a draft nobody approved, a stale price list or a file the user was never cleared to see. A better model does not fix that. Better governed inputs do. This kit makes that claim testable.

It is an invitation. Take it, run it against your own catalog and agents, break it, and publish what you find.

> **Found a gap?** [Report it](../../issues/new?template=gap_report.yml), no code needed. Five of the ten gaps fixed so far were reported in public review within three days of publication, and are credited in [`FINDINGS.md`](FINDINGS.md). How it works: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## What is in the box

| Folder | What it is |
| --- | --- |
| `SPEC.md` | Normative spec: prerequisites, records, the read decision and its fixed check order, enforcement, actions, models, the MCP binding, conformance levels, catalog mapping |
| `demo/` | Interactive demo: one self-contained page running the gate in the browser, with all 104 cases. Live at https://mfea-control-plane-demo.vercel.app, or open `demo/index.html` |
| `docs/` | The whitepaper (PDF) and the two-page brief |
| `mfea/gate.py` | Reference gate in Python (no dependencies) |
| `policy/mfea.rego` | The same read decision in Open Policy Agent (Rego v1) |
| `demo/gate.js` | The same decision in JavaScript, checked against Python on 15,000 random decisions (`conformance/differential.py`) |
| `tools/rego_differential.py` | Rego vs Python on random requests with deep lineage (slower; run after changing a gate) |
| `conformance/` | 104 cases: the 12 hard cases, 33 more from v0.1, 11 for the v0.2 extensions, 4 horizon cases, 25 for v0.2.1 (lineage and action re-checks) and 19 for v0.2.2 (epoch, reuse and handoff, official sources, date source, replay); a runner that checks both implementations and backward compatibility; a mutation test with 61 seeded faults |
| `schemas/` | JSON Schemas: asset, concept, agent card, model profile, request, decision, context packet |
| `mcp_server/` | MCP binding with four tools (`mfea_find`, `mfea_read`, `mfea_explain`, `mfea_act`) and an end-to-end test |
| `competency/` | The 15 competency questions as SQL over a relational version of the core ontology |
| `harness/` | Shadow-mode report (violation, coverage and incremental gap with cluster-bootstrap intervals) and the blind review sampler |
| `domain_study/` | Five-arm H6 study harness: ungoverned RAG, native controls, MFEA gate, fine-tuned, fine-tuned + gate. Runs on a local model with `--model ollama:<name>` |
| `adapters/` | Mirror-don't-migrate mapping for Knowledge Catalog, Collibra, Alation, Purview and spreadsheets, plus a CSV adapter |
| `domain_packs/` | Tax and agriculture examples; healthcare, education, logistics and accounting invited |
| `protocol/` | Pre-registration, analysis plan, review rubric, H6 protocol, deviation log |
| `ASSUMPTIONS.md` | The ten assumptions this version rests on, how to tell when each fails, and what the spec will do then |
| `reports/` | What the kit has shown so far, and what it has not (`EVIDENCE.md`) |

## Run it (5 minutes)

    pip install -r requirements.txt      # plus the OPA binary on PATH
    make check

Expected: 104/104 cases (67 read cases on both implementations), 45/45 v0.1 cases unchanged, 61/61 mutants caught, 0 mismatches between Python and JavaScript on 15,000 random decisions, 15/15 competency questions, 12/12 MCP checks.

## Start in your organisation (Level 1, shadow mode)

1. Check the prerequisites in SPEC section 2. Most stalls happen at P1 (one identity per agent) and P6 (a named owner per asset).
2. Export assets from your catalog and map them with an adapter. Add the three missing attributes: expiry, purposes, contested.
3. Put the gate in decide-only mode in front of one agent. Block nothing; log everything.
4. Register the study (protocol/preregistration.md) before you look at the numbers.
5. After at least 30 days, run `harness/shadow_report.py` and the blind review sample. Publish the result, whatever it is.

## What this kit claims, and does not

It claims that a fixed model given governed inputs answers from fewer unsafe sources, discloses nothing it should not, and abstains when nothing readable exists. It does not claim that governance makes a model reason better, that the governed corpus is complete, or that a gate can make a model forget what fine-tuning put into its weights. All results so far are synthetic (`reports/EVIDENCE.md`).

## Cite and contribute

The whitepaper: Rao, V. (2026). *Governing Enterprise Data for AI Agents: A Metadata-First Operating Model (MFEA 2.0)*. Zenodo. https://doi.org/10.5281/zenodo.25555834 (all versions; v1.0 is https://doi.org/10.5281/zenodo.25555835)


See `CITATION.cff`, `CONTRIBUTING.md`, `FINDINGS.md` and `GOVERNANCE.md`. The most useful contribution is a replication; the second most useful is a hard case the gate gets wrong.
