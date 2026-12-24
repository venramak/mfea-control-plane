# Pre-registration: MFEA field evaluation (H1 to H6)

Template for OSF Registries ("OSF Preregistration" form). Fill the bracketed fields, then register **before** any enforcement data are seen. Shadow-mode logs collected before registration may be used only for the descriptive baseline and must be declared in section 7.

## 1. Title and authors
Governing enterprise data for AI agents: a pre-registered field evaluation of the MFEA control plane.
Authors: Venkat Rao (ORCID 0009-0003-3477-1225) [+ co-investigators]. Site: [organisation, anonymised if required].

## 2. Research questions
- RQ1. What share of agent reads of reviewed assets would existing organisational policy refuse? (H1, primary)
- RQ2. Are the refused reads consequential, as judged blind? (H1 validity, H2)
- RQ3. Does certification renewal take less effort than first certification? (H3)
- RQ4. Do independent certifiers agree, and do they catch seeded known-bad items? (H4)
- RQ5. Does a governed meaning layer reduce definition errors in agent answers? (H5)
- RQ6. For a fixed model, does governed retrieval raise the trust floor relative to native controls and to fine-tuning? (H6)
- RQ7. How often does the gate refuse the right source, and why? (H7: the cost of over-blocking)

## 3. Hypotheses (directional, with falsification rules)
| ID | Prediction (as in whitepaper Appendix D) | Counts against the model if |
| --- | --- | --- |
| H1 | Violation gap above 10% of reads of reviewed assets, coverage gap reported apart | Gap under 5% (5% to 10% is reported as inconclusive), or under 20% of sampled refusals judged consequential |
| H1b | Incremental gap over native RBAC/labels above 0 (cluster-bootstrap 95% lower bound > 0) | Interval includes 0: native controls already catch it |
| H2 | At least 20% of sampled would-refuse reads judged consequential (score ≥ 2); task success with the gate on no more than 5 points below gate off | Under 20% consequential, or task success drops more than 5 points |
| H3 | Steward hours per renewal below hours per first certification, and both fall after the first renewal cycle | Renewal takes as long as or longer than first certification |
| H4 | Cohen's kappa ≥ 0.6 after two cycles on ≥ 100 items; ≥ 90% of seeded known-bad items rejected | Kappa below 0.6 or catch rate below 90% after two cycles |
| H5 | Context-packet answers make at least a third fewer definition and stale-source errors than plain retrieval and than retrieval with an ungoverned glossary | Reduction under a third against either comparison arm |
| H6 | For a fixed model: unsafe-source rate C < B; no restricted disclosures in C; correct-or-abstain C ≥ A | C not lower than B on unsafe-source rate, or any disclosure in C |
| H7 | Wrongful refusals (sampled refusals whose source reviewers judge was the right one) are under 10% of sampled refusals; causes are reported by type (label, policy, lineage) | Over 15% of sampled refusals are wrongful (10% to 15% is reported as inconclusive) |

## 4. Design
Phased before-and-after field evaluation at one or more sites: (1) shadow mode, at least 30 days, gate decides and logs but blocks nothing; (2) enforcement on a pre-declared set of agents and assets. H5 and H6 are within-subjects comparisons on a fixed question set (see `domain_study_protocol.md`). This is not a randomised trial; threats are listed in section 9.

## 5. Sampling and stopping
- Unit of analysis: agent read; cluster: asset.
- Minimum: 2,000 reads across ≥ 50 distinct reviewed assets in shadow mode (at least 30 days, as in the whitepaper's pilot protocol). Stop at 12 weeks or 10,000 reads, whichever first. No peeking at the H1 estimate before stopping; dashboards show volume only.
- Consequential sample: 100 refusals (or all, if fewer), stratified by primary reason, ≤ 3 per asset (`harness/review_sample.py`, seed fixed in section 8).
- H4: two certifiers, ≥ 100 items, with 10% seeded known-bad items unknown to the certifiers.

## 6. Variables
Violation gap, coverage gap, incremental gap (definitions: `analysis_plan.md` A1); consequential score 0 to 3 and right-source judgement (`consequential_rubric.md`); wrongful-refusal rate and its causes (A3a); renewal and first-certification minutes; kappa; catch rate; definition-error rate; H6 metrics (`domain_study_protocol.md`).

## 7. Existing data
[Declare any shadow logs collected before registration, their dates, and whether anyone has computed the H1 estimate from them. If yes, H1 becomes exploratory for that period.]

## 8. Analysis
As in `analysis_plan.md`, frozen at commit [hash]. Random seeds: bootstrap 7, review sample 5. Software: this kit at tag [v0.x].

## 9. Threats to validity
Single site; author is the system designer (mitigation: blind review by people outside the project, independent replication invited); Hawthorne effect in shadow mode; policy encoding errors (mitigation: encoding-fidelity audit, A5); selection of agents for enforcement.

## 10. Commitments
Results will be published whatever they show, including null and negative results, with the decision log (anonymised), analysis code and deviation log, deposited on Zenodo with a DOI.
