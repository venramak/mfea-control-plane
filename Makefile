.PHONY: check conformance mutation differential competency mcp study harness demo
check: conformance mutation differential competency mcp study harness
conformance: ; python conformance/run.py --json reports/conformance.json
mutation:    ; python conformance/mutation.py --json reports/mutation.json
differential: ; python conformance/differential.py --json reports/differential.json
demo:        ; python demo/build.py
competency:  ; python competency/run_cq.py --json reports/competency.json
mcp:         ; python mcp_server/test_mcp.py
study:       ; python domain_study/run_study.py --json reports/h6_mechanism_study.json
harness:     ; python harness/synth_log.py examples/synthetic_shadow_log.jsonl && python harness/shadow_report.py examples/synthetic_shadow_log.jsonl --json reports/synthetic_shadow_report.json > /dev/null
