# Analysis plan (frozen before enforcement data are seen)

**A1. Definitions.** From the decision log:
- Violation gap = refused reads of reviewed assets ÷ reads of reviewed assets. A *reviewed* asset has an owner and a policy record.
- Coverage gap = reads that touched unreviewed assets ÷ all reads. Reported separately, never added to the violation gap.
- Incremental gap = refused reads that native RBAC/labels allowed ÷ reads of reviewed assets that native controls allowed.

**A2. Uncertainty.** Reads of one asset are correlated. The primary interval is a cluster bootstrap by asset (2,000 resamples, percentile 95%, seed 7). Wilson intervals are reported for comparison only. Rationale: in 60 synthetic studies with clustered refusals, Wilson intervals covered the planted value in 43% of studies and the cluster bootstrap in 90% (`reports/harness_calibration.json`).

**A3. Consequential check.** Score the blind sample with the rubric. Report the share scoring ≥ 2 with a Wilson interval (the sample is capped at 3 reads per asset). Pre-registered rule: under 20% counts against H1.

**A3a. Wrongful refusals (H7).** In the same blind sample, wrongful-refusal rate = refused reads scored "right source: yes" ÷ refused reads with a yes or no answer ("unsure" is reported apart). Report it with a Wilson interval, and estimate wrongly refused reads as a share of all reads of reviewed assets as violation gap × wrongful-refusal rate. Break wrongful refusals down by likely cause (label, policy, lineage, unknown); label errors are reported as a finding about catalog quality, not only about the gate. Pre-registered rule: over 15% counts against H7.

**A4. Precision.** With about 2,000 reads over 50 to 120 assets and a true gap near 10%, the synthetic runs gave a cluster interval about 9 to 10 percentage points wide. A gap of 5% can therefore be distinguished from zero, but not estimated to better than about ±5 points. Use more assets rather than more reads per asset to narrow it.

**A5. Encoding fidelity.** Before enforcement, two people independently encode 30 written policies into gate rules; report agreement and every disagreement. Run the conformance suite at the deployed commit and publish the report.

**A6. Seeded faults.** Report the mutation score of the deployed gate (`conformance/mutation.py`); a survivor must be explained or fixed before enforcement.

**A7. H3 to H6.** H3: median and interquartile range of minutes, paired by asset where possible. H4: Cohen's kappa with a bootstrap CI; catch rate of seeded items. H5 and H6: paired comparison on the same questions (McNemar's test for correct-or-abstain; exact counts for disclosures).

**A8. Deviations.** Any change after registration goes in `deviation_log.md` with its date, reason and whether it was made before or after seeing outcome data.
