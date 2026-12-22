# Domain packs

A domain pack is what a team adds to the core to govern one domain: its concepts, its purposes (and which are time-sensitive, merge definitions or are high-risk), the hard cases it must pass, and the regulatory preconditions to check **before** any agent is built. The core ontology and the gate do not change.

| Pack | Status | What makes the domain hard | Precondition to check first |
| --- | --- | --- | --- |
| `tax.yaml` | example, used by `domain_study/` | effective-dated rules; superseded rates; client confidentiality | professional-secrecy duties; who may give tax advice |
| `agriculture.yaml` | example | advisories that go stale in days; region-specific rules; pesticide labels withdrawn | label and advisory authority; local language |
| healthcare | invited | clinical guidance superseded; patient data; consent | health-data law (e.g. HIPAA in the US, DPDP Act in India); clinical-safety sign-off; whether the use is a regulated medical device |
| education | invited | minors' data; curriculum versions by board and year | child-data rules and parental consent; school policy |
| logistics | invited | rate cards and customs rules that change; partner data | contract terms on data sharing |
| accounting | invited | standards by period; close calendars; ledger actions | segregation of duties; audit-trail requirements |

These preconditions are prompts for a qualified reviewer, not legal advice. A pack is accepted when its hard cases are added to `conformance/cases.yaml` and pass on both implementations.
