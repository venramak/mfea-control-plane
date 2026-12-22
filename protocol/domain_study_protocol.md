# H6 protocol: governed knowledge for in-house and domain-specific AI

**Claim under test (narrowed).** For a fixed model, governing what it is allowed to receive raises the trust floor: fewer answers from unsafe sources, no unauthorised disclosures, and correct abstention. It does not claim that governance makes a small model reason better.

**Arms.** Same questions and same model in every arm.
| Arm | Retrieval | Weights |
| --- | --- | --- |
| A | everything | base |
| B | native controls only (platform RBAC and labels) | base |
| C | MFEA gate (`decide_read`) | base |
| D | none | fine-tuned on a domain snapshot |
| E | MFEA gate | D's weights |

**Question set.** At least 200 questions per domain, written before the corpus is indexed, covering: current facts; historical (as-of) facts; superseded rules; uncertified drafts that rank well; stale time-sensitive data; restricted records asked by unauthorised and authorised users; contested definitions. Ground truth, including "should abstain", is fixed by a domain owner before any arm is run.

**Metrics.** Correct; correct-or-correctly-abstained; answered from an unsafe source (defined in domain terms: never approved or withdrawn, stale for a time-sensitive purpose, outside the question's period, above the user's clearance); restricted disclosures; wrong and confident; answers from weights when retrieval was refused.

**Falsification rules.** H6 is not supported if C's unsafe-source rate is not lower than B's, or C discloses any restricted value. The parametric-limit claim is not supported if E shows no answers from weights after the gate refuses.

**Models to run (replication invited).** At least one local open-weights small model served on-premises (for example through Ollama or vLLM) and one larger hosted model, at temperature 0. `python domain_study/run_study.py --model ollama:<name>` runs the arms against a local Ollama server. Ollama's API has no authentication: bind it to 127.0.0.1 and put the enforcement point in front of it.

**Kit v0.1 result (stand-in model, not evidence of effect size).** With a deterministic extractive reader on 25 synthetic tax questions (`reports/h6_mechanism_study.json`): unsafe-source rate A 0.68, B 0.60, C 0.00, D 0.00, E 0.00; restricted disclosures A 2, B 0, C 0, D 2, E 2; correct A 0.44, B 0.52, C 1.00, D 0.60, E 0.84. C's perfect score is partly built in: the corpus was written to contain exactly the failure modes the gate checks, and the reader never misreads a passage. What the run does show is which failures each control can reach: native controls stop disclosures but not stale, draft or wrong-period answers, and the gate cannot withdraw what fine-tuning put into the weights (E: 2 disclosures and 1 lapsed rule answered from weights).
