## What this changes

## Checklist
- [ ] A case that failed before this change and passes after it (or: no behaviour change)
- [ ] All three implementations changed if the read decision changed (`mfea/gate.py`, `policy/mfea.rego`, `demo/gate.js`)
- [ ] `make check` passes; `python tools/rego_differential.py` passes if a gate changed
- [ ] Spec requirement id added or updated; new read checks appended, not inserted
- [ ] `FINDINGS.md` and `CHANGELOG.md` updated if this fixes a gap, with credit
