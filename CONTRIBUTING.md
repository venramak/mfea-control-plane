# Contributing

MFEA gets better when people break it. Every gap found so far was found by running the kit or by someone asking a sharp question in public, and each one now has a test so it can't come back. You can help without writing any code.

## The quickest way to help: report a gap

If you think the gate gets something wrong, or the spec doesn't cover a case, [open a gap report](../../issues/new?template=gap_report.yml). You only need to say three things:

1. **What you tried.** The situation, in plain words. "A chunk of a contract on legal hold" is enough.
2. **What the gate did** (or what you think it would do).
3. **What it should have done, and why.**

You don't need to be sure. "I think this might be wrong" is a good report. If you saw the problem in a comment thread or a conversation, a maintainer can file it for you, with your name.

**If the gap could expose data in a system that is already running, don't post it publicly.** Use private reporting instead (see `SECURITY.md`).

## What happens to a report

1. **Triage, within a week.** A maintainer replies and labels it: *confirmed*, *needs more information*, *by design* (with the reason), or *duplicate*.
2. **A test first.** A confirmed gap is written as a conformance case that fails on the current gate. This is the most important step: it proves the gap is real, and once fixed it can never quietly return.
3. **The fix.** The spec gets a requirement, and every implementation (Python, Rego, JavaScript) is changed until all tests pass, including the earlier ones.
4. **A seeded fault.** A deliberately broken version of the new rule is added to the mutation test, to show the new case really tests it.
5. **Credit.** The finding goes into `FINDINGS.md` and `CHANGELOG.md` with your name (or anonymously, if you prefer), and into the next version of the whitepaper.

## Other ways to contribute

In rough order of value:

| Contribution | Who it suits | Where to start |
| --- | --- | --- |
| **Run the 30-day shadow test** in your organisation and publish the number, whatever it is | Data, AI or governance leads | `protocol/` and the README section "Start in your organisation" |
| **Submit a test case** the gate gets wrong, as YAML | Anyone comfortable reading YAML | [Test case form](../../issues/new?template=test_case.yml), or a pull request to `conformance/cases.yaml` |
| **Write a third implementation** in another language or policy engine (Cedar, OpenFGA, SQL, a catalog's own policy layer) | Engineers | `SPEC.md` section 4; pass the read cases written by someone else |
| **Build an adapter** for a real catalog, tested on a real export | Catalog practitioners | `adapters/README.md` |
| **Add a domain pack** with its own hard cases | Domain experts (health, banking, education, logistics…) | `domain_packs/README.md` |
| **Rerun the mechanism study on a real model** | ML engineers, researchers | `domain_study/run_study.py --model ollama:<name>` |
| **Work on an open problem** | Researchers | The list below |

## Open problems we know about

These are not solved, and contributions are especially welcome:

- **Wrong labels.** The gate enforces whatever the catalog says. How do you detect that a classification, owner or expiry date is wrong before it causes a wrong refusal or a leak?
- **Rubber-stamp renewal.** Trust expires unless renewed, but an owner of hundreds of assets can renew them all in one click. How do you tell a real review from a careless one?
- **Combining allowed pieces.** Several agents, each reading only what it may, can together infer what none of them may see. A per-read gate cannot detect that.
- **Exceptions that never reach a document.** Teams often follow an approved exception that was never written into the official policy. The gate can only check what is recorded, so that practice is invisible to it. How do you surface those exceptions and turn them into records with an owner, a scope and an expiry? (Raised in public review by Rafael Amar.)
- **Cost and speed.** No measured figures yet for labelling a real corpus or for the delay a check adds to each read.

## How changes are decided

See `GOVERNANCE.md`. In short:

- **Test cases and fixes** that keep every existing case passing: accepted by a maintainer.
- **Changes to how the gate decides** (new checks, new reason codes, new contracts): proposed in an issue first, open for comment for at least 7 days.
- **The ten invariants** (`SPEC.md` section 12.0): a change to one makes a different specification, not a new version. Proposals are welcome, but the bar is very high.

## Rules for pull requests

- Every change to the read decision changes all three implementations (`mfea/gate.py`, `policy/mfea.rego`, `demo/gate.js`) and passes `make check`.
- Every spec change gets a requirement id (R-x.y) and at least one case. New read checks are appended to the check order, never inserted (R-12.0a).
- After changing either the Python or Rego gate, also run `python tools/rego_differential.py`.
- Run `python demo/build.py` so the demo carries the new cases.
- Be kind in review. Everyone here is trying to make agents safer to use.

By contributing you agree that your code is licensed under Apache-2.0 and your text under CC BY 4.0, as the rest of the repository is.
