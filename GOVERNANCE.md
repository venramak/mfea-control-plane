# Governance

How decisions about the specification and the kit are made.

## Roles

- **Maintainer.** Venkat Rao (ORCID 0009-0003-3477-1225) is the maintainer for now. The maintainer triages reports, reviews changes, cuts releases and keeps `FINDINGS.md` honest.
- **Reviewers.** People who have contributed accepted findings, cases or implementations may be invited to review. When there are at least three active reviewers, a change to how the gate decides needs one reviewer's approval besides the maintainer's.
- **Contributors.** Anyone who reports a gap, submits a case, or sends a change.

## Three kinds of change

| Kind | Examples | How it is decided |
| --- | --- | --- |
| **Fix** | A failing case, a crash, a rule that exists in prose but not in code, documentation | Accepted by the maintainer once `make check` passes and every earlier case keeps its outcome and primary reason |
| **Extension** | A new check, reason code, contract, record field or case type | An issue labelled `proposal`, open for comment for at least 7 days, then a minor version. New read checks are appended, never inserted (R-12.0a) |
| **Invariant change** | Changing any of I1 to I10 | Not a new version of MFEA but a different specification. Proposals are discussed in the open; the maintainer will not accept one without public support from people outside the project |

## Principles

- **A test before a fix.** Nothing is fixed until a case shows it failing.
- **Credit by default.** Reporters are named in `FINDINGS.md`, `CHANGELOG.md` and the next whitepaper version, unless they ask not to be.
- **Disagreement is recorded.** A report closed as *by design* says why, and stays visible.
- **The record is public.** Findings, deviations from the study plan, and negative results are published, not hidden.

## Releases

Fix releases (0.2.x) go out as soon as a confirmed gap is fixed. Each release is tagged on GitHub and archived on Zenodo, so a conformance claim can name an exact version.
