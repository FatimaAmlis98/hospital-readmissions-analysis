# Hospital readmissions: where should quality-improvement resources go?

*One-page brief. Data: CMS Hospital Readmissions Reduction Program FY2026 (discharges July 2021 to June 2024) and
Hospital General Information (October 2026 release). Data: 2,804 acute-care hospitals and 11,720 hospital-condition
ratios. Method and every number: [stats_summary.md](stats_summary.md), [EDA notebook](../notebooks/01_eda.ipynb),
[stats notebook](../notebooks/02_statistical_tests.ipynb), [cleaning log](cleaning_log.md).*

## Bottom line

Excess readmissions are concentrated. **The worst 10% of hospitals (281 sites, ratio of 1.07 or higher) account
for about 41% of all estimated excess readmissions.** A hospital's overall quality (star rating) and its state
explain far more of the gap than ownership or size do. Resources should go to specific low-rated hospitals and
to heart failure and pneumonia care, not be spread across hospital categories.

## Key findings

1. **Star rating is the strongest signal.** Median readmission ratio falls steadily from 1.043 at 1-star
   hospitals to 0.966 at 5-star hospitals (Spearman rho = -0.42, 95% CI -0.45 to -0.39). In the adjusted model,
   each extra star means about 2.1 percentage points fewer excess readmissions.
2. **Geography is the second strongest.** State explains about 11% of the variation in rank (epsilon² = 0.106).
   The highest median ratios are in Massachusetts (1.038), New Jersey (1.036), West Virginia (1.031), Mississippi
   (1.028) and Illinois (1.022). The lowest are in Oregon, Utah, Washington and Colorado (about 0.96 to 0.97).
3. **For-profit hospitals run slightly higher.** Their median ratio is 1.015, compared with 0.998 for non-profits
   and 0.954 for physician-owned hospitals. That is about 1 percentage point more excess readmissions after
   adjusting for size and rating (95% CI +0.4 to +1.6). The difference is real but small (epsilon² = 0.026).
4. **Size cuts both ways.** Small hospitals have slightly higher ratios (median 1.011 vs 1.000 for the largest
   quartile). Yet large hospitals are flagged "worse than national" far more often (80% vs 56%). That is a
   precision effect: with more patients, a small excess becomes statistically detectable. **Do not use CMS's
   "worse than national" flag alone to compare hospitals of different sizes.**
5. **Heart failure and pneumonia carry the burden.** Heart failure has the highest readmission rate (median
   predicted 19.3%; COPD 17.9%, pneumonia 15.4%), and the two conditions together account for 77% of estimated
   excess readmissions (4,856 and 4,525 out of 12,245 over the three-year period).

## Recommendations

1. **Target the top-decile hospitals directly, starting with 1- and 2-star sites.** 281 hospitals produce about
   41% of the excess, and 55% of them are rated 1 or 2 stars (vs 26% of all hospitals). Fund transition-of-care programs there: a follow-up call within 72 hours, a clinic visit
   within 7 days, and medication reconciliation at discharge. *Evidence: chart 01, T6, adjusted model.*
   *Estimated impact:* bringing these hospitals down to a ratio of 1.00 would remove roughly 5,000 readmissions
   over three years, about 40% of the national excess.
2. **Build heart failure and pneumonia bundles first.** These two conditions hold three-quarters of the excess.
   Use heart-failure home monitoring and diuretic titration plans, and pneumonia discharge criteria and early
   follow-up. *Evidence: charts 02 and 03.*
3. **Run regional collaboratives in the highest-ratio states.** Start with MA, NJ, WV, MS and IL, and pair
   struggling hospitals with 4- and 5-star peers in the same state. State effects are larger than ownership
   effects, so organise by region, not by hospital type. Within those states, for-profit sites deserve a closer
   look. *Evidence: T2, T5, chart 05.*

## Limitations

- **Observational, not causal.** These are associations. Star rating, state and ownership may stand in for
  things this data lacks, such as patient income, rurality, teaching status, staffing and post-acute care supply.
- **No patient-level detail.** CMS publishes only risk-adjusted hospital ratios, so we cannot check its risk
  adjustment or model individual patients.
- **Medicare fee-for-service, six conditions, 2021 to 2024.** The results do not describe all patients or
  conditions. The period includes COVID-era disruption.
- **Suppression.** Ratios with fewer than 25 cases are hidden, and 343 hospitals have every discharge count
  suppressed. Small hospitals are therefore under-represented.
- **Size is a proxy.** The data has no bed count, so we use Medicare discharge volume for the six conditions.
- **Excess readmissions are estimates.** We approximate them as (ratio − 1) × discharges × expected rate, summed
  over hospital-condition pairs with a ratio above 1, only where CMS reports discharges.
- **Large sample.** With 2,800 hospitals, almost every test is "significant". Read the effect sizes: most are
  small, and only star rating and state reach a medium effect.
