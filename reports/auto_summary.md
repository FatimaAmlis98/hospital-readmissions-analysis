# Hospital readmissions: where should quality-improvement resources go?

*Executive summary. Data: CMS Hospital Readmissions Reduction Program and Hospital General Information files. Performance period: 2021-07-01 to 2024-06-30. Full method and numbers: [stats_summary.md](stats_summary.md), [EDA notebook](../notebooks/01_eda.ipynb), [stats notebook](../notebooks/02_statistical_tests.ipynb).*

## Bottom line

Excess readmissions are concentrated, not spread evenly. A tenth of hospitals produce about 41% of the estimated excess, and the gaps line up with condition, state, volume and ownership. Target those hospitals and conditions first.

## Key findings

1. **63% of 2,804 hospitals** have at least one readmission measure worse than the national rate, and 52% readmit more patients than CMS expects overall (ERR > 1).
2. **Ownership matters, modestly.** Share worse than national: For-profit 64%; Non-profit 64%; Government 64%; Physician-owned 36% (Cramér's V = 0.08, Holm p < 0.001). Median readmission ratio is highest for For-profit hospitals (1.015).
3. **Volume matters.** The largest-volume quartile is worse than national 80% of the time vs 56% for the smallest (median ERR 1.000 vs 1.011). Part of this is statistical: small hospitals rarely have enough cases to be flagged.
4. **Geography matters.** Highest median ratios: MA (1.038), NJ (1.036), WV (1.031), MS (1.028), IL (1.022) (epsilon² = 0.106).
5. **Quality travels together.** Better star ratings go with lower readmission ratios: Spearman rho = -0.42 [-0.45, -0.39].

## Recommendations

1. **Concentrate on the top decile of hospitals, not the average one.** The 281 hospitals with the highest ratios (ERR >= 1.070) account for about 41% of all estimated excess readmissions. A targeted program (transition-of-care nurses, post-discharge calls within 72 hours, medication reconciliation) at these sites reaches the most avoidable readmissions per dollar. Evidence: `reports/stats_summary.md` T2/T4, chart 01.
2. **Lead with Heart failure and Pneumonia.** These conditions carry the most estimated excess readmissions (4,856 and 4,525 per performance period). Condition-specific bundles (discharge education, early follow-up visit, home monitoring for heart failure) give the biggest lift. Evidence: charts 02 and 03.
3. **Use state and ownership to choose regions and partners.** Start in MA, NJ, WV, where median ratios are highest. Within those regions, look first at For-profit hospitals, which have the highest median readmission ratio. Pair struggling hospitals with high-star peers for learning collaboratives, since star rating and readmissions move together. Evidence: T1, T5, T6 and the adjusted model.

## Limitations

- **Observational, not causal.** These are associations. Ownership or size may stand in for things the data does not have (patient income, rurality, teaching status, staffing).
- **No patient-level data.** CMS publishes risk-adjusted hospital-level ratios only, so we cannot model individual patients or check CMS's risk adjustment.
- **Medicare fee-for-service only, six conditions.** Results do not describe all patients or conditions.
- **Suppression.** Hospitals with fewer than 25 cases for a condition have no ratio, so small hospitals are under-represented and rarely flagged 'worse than national'.
- **Size is a proxy.** The file has no bed count; we use Medicare discharge volume for these conditions.
- **Many comparisons.** p-values are Holm-corrected, but effect sizes are mostly small: statistically real does not mean large.
