# Contributing

The most valuable contributions, in order:

1. **A replication.** Run the kit at your organisation (shadow mode is enough), follow `protocol/`, and publish the report, whatever it shows. Negative and null results are as welcome as positive ones and will be listed in the results registry beside them.
2. **A new hard case** that the current gate gets wrong. Add it to `conformance/cases.yaml` with the expected result, open an issue, and say how you found it.
3. **A third implementation** of the read decision (any language, any policy engine: Cedar, OpenFGA, SQL, a catalog's own policy layer). Passing all read cases written by someone else is the strongest test of whether the spec is unambiguous.
4. **An adapter** for a catalog (see `adapters/README.md`), with a test that maps a real export.
5. **A domain pack** (see `domain_packs/README.md`), with its hard cases.
6. **A real-model H6 run** (`domain_study/run_study.py --model ollama:<name>`), with the model, version, hardware and question set named.

Rules: every change to the read decision changes both implementations and passes `make check` (conformance, mutation, competency, MCP). Every spec change gets a requirement id and a case.
