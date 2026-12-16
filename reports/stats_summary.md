# Statistical test summary

Unit: one hospital. Outcome: discharge-weighted mean Excess Readmission Ratio (ERR) across the six HRRP conditions, or CMS's 'worse than national' flag. Groups with fewer than 20 hospitals are left out. p (Holm) is corrected for running all tests in this table together. Effect sizes have 95% bootstrap CIs.

| ID | Hypothesis (H1) | Test | n | Statistic | p | p (Holm) | Effect size [95% CI] | Plain-English conclusion |
|---|---|---|---:|---:|---:|---:|---|---|
| T1 | Share of hospitals 'worse_than_national' differs by ownership | Chi-square test of independence | 2,799 | 18.972 | < 0.001 | < 0.001 | Cramér's V = 0.082 [0.048, 0.121] | Ownership type and being worse than national: real but negligible association. For-profit: 64%; Non-profit: 64%; Government: 64%; Physician-owned: 36% |
| T2 | Readmission ratio distribution differs by ownership | Kruskal-Wallis H | 2,799 | 73.520 | < 0.001 | < 0.001 | Epsilon² = 0.026 [0.017, 0.041] | Readmission ratio across ownership types: real but small association. For-profit: median 1.015 (n=539); Government: median 1.002 (n=384); Non-profit: median 0.998 (n=1820); Physician-owned: median 0.954 (n=56) |
| T3 | Share of hospitals 'worse_than_national' differs by size_band | Chi-square test of independence | 2,461 | 103.502 | < 0.001 | < 0.001 | Cramér's V = 0.205 [0.167, 0.245] | Hospital volume and being worse than national: real but small association. Q4 largest: 80%; Q3: 75%; Q2: 65%; Q1 smallest: 56% |
| T4 | Readmission ratio distribution differs by size_band | Kruskal-Wallis H | 2,461 | 22.264 | < 0.001 | < 0.001 | Epsilon² = 0.009 [0.004, 0.019] | Readmission ratio across volume quartiles: real but negligible association. Q1 smallest: median 1.011 (n=616); Q2: median 1.007 (n=615); Q3: median 1.003 (n=615); Q4 largest: median 1.000 (n=615) |
| T5 | Readmission ratio distribution differs by state | Kruskal-Wallis H | 2,659 | 281.269 | < 0.001 | < 0.001 | Epsilon² = 0.106 [0.097, 0.140] | Readmission ratio across states: real but medium association. MA: median 1.038 (n=52); NJ: median 1.036 (n=61); WV: median 1.031 (n=22); MS: median 1.028 (n=50); IL: median 1.022 (n=108); FL: median 1.017 (n=162); CA: median 1.017 (n=250); KY: median 1.017 (n=59); NY: median 1.014 (n=123); LA: median 1.013 (n=67); AR: median 1.012 (n=37); AL: median 1.011 (n=62); GA: median 1.009 (n=88); OH: median 1.006 (n=110); PA: median 1.005 (n=123); TX: median 1.005 (n=241); AZ: median 1.004 (n=57); MI: median 1.003 (n=82); CT: median 1.001 (n=25); NC: median 1.000 (n=77); TN: median 0.997 (n=71); SC: median 0.997 (n=51); MO: median 0.996 (n=61); IN: median 0.995 (n=74); VA: median 0.992 (n=69); OK: median 0.986 (n=64); NE: median 0.985 (n=22); MN: median 0.984 (n=43); NM: median 0.983 (n=23); MD: median 0.980 (n=41); WI: median 0.976 (n=63); IA: median 0.974 (n=29); KS: median 0.972 (n=41); CO: median 0.969 (n=45); WA: median 0.969 (n=45); UT: median 0.961 (n=29); OR: median 0.961 (n=32) |
| T6 | Readmission ratio is monotonically related to star_rating | Spearman rank correlation | 2,612 | -0.423 | < 0.001 | < 0.001 | Spearman rho = -0.423 [-0.454, -0.391] | Star rating and readmission ratio: real but medium association (higher rating, lower ratio). |
| T7 | Readmission ratio differs between emergency_services = Yes vs No | Mann-Whitney U | 2,804 | 276908.000 | 0.011 | 0.011 | Rank-biserial r = 0.110 [0.015, 0.202] | Emergency services and readmission ratio: real but small association. Yes: median 1.002 (n=2613); No: median 0.994 (n=191) |

## Assumption checks

- **T1 (Chi-square test of independence)**: Min expected count 20.5 (OK, all >= 5); hospitals assumed independent.
- **T2 (Kruskal-Wallis H)**: Independent hospitals; ordinal outcome OK. Spread similar across groups? Brown-Forsythe p=8.52e-51 (no, so read as stochastic dominance, not a pure median shift).
- **T3 (Chi-square test of independence)**: Min expected count 191.7 (OK, all >= 5); hospitals assumed independent.
- **T4 (Kruskal-Wallis H)**: Independent hospitals; ordinal outcome OK. Spread similar across groups? Brown-Forsythe p=1.07e-10 (no, so read as stochastic dominance, not a pure median shift).
- **T5 (Kruskal-Wallis H)**: Independent hospitals; ordinal outcome OK. Spread similar across groups? Brown-Forsythe p=0.000312 (no, so read as stochastic dominance, not a pure median shift).
- **T6 (Spearman rank correlation)**: Monotonic (not necessarily linear) relationship; independent hospitals.
- **T7 (Mann-Whitney U)**: Independent groups; Brown-Forsythe p=1.04e-22 for equal spread. Small group n=191.

## Post-hoc pairwise comparisons (Mann-Whitney U, Holm-corrected within each family)

Rank-biserial r > 0 means the first group tends to have *higher* readmission ratios.

| Family | A | B | Median A | Median B | p (Holm) | r [95% CI] |
|---|---|---|---:|---:|---:|---|
| ownership | For-profit | Government | 1.015 | 1.002 | < 0.001 | +0.152 [+0.084, +0.222] |
| ownership | For-profit | Non-profit | 1.015 | 0.998 | < 0.001 | +0.198 [+0.143, +0.254] |
| ownership | For-profit | Physician-owned | 1.015 | 0.954 | < 0.001 | +0.455 [+0.272, +0.623] |
| ownership | Government | Non-profit | 1.002 | 0.998 | 0.053 | +0.063 [+0.006, +0.127] |
| ownership | Government | Physician-owned | 1.002 | 0.954 | < 0.001 | +0.401 [+0.213, +0.578] |
| ownership | Non-profit | Physician-owned | 0.998 | 0.954 | < 0.001 | +0.357 [+0.166, +0.527] |
| size_band | Q1 smallest | Q2 | 1.011 | 1.007 | 0.008 | +0.101 [+0.041, +0.164] |
| size_band | Q1 smallest | Q3 | 1.011 | 1.003 | 0.002 | +0.116 [+0.047, +0.182] |
| size_band | Q1 smallest | Q4 largest | 1.011 | 1.000 | < 0.001 | +0.145 [+0.071, +0.210] |
| size_band | Q2 | Q3 | 1.007 | 1.003 | 0.785 | +0.019 [-0.042, +0.081] |
| size_band | Q2 | Q4 largest | 1.007 | 1.000 | 0.386 | +0.050 [-0.011, +0.111] |
| size_band | Q3 | Q4 largest | 1.003 | 1.000 | 0.785 | +0.028 [-0.029, +0.091] |

## Adjusted model (OLS, HC3 robust standard errors)

Outcome: (ERR - 1) x 100, i.e. percent more readmissions than expected. n=2461, R²=0.186, reference: Non-profit, Q1 smallest. Each coefficient is the difference in that outcome holding the other traits constant.

| Term | Coef (pct points) | 95% CI | p |
|---|---:|---|---:|
| Intercept | +7.99 | [+7.18, +8.80] | < 0.001 |
| ownership = For-profit | +0.98 | [+0.39, +1.57] | 0.001 |
| ownership = Government | -0.06 | [-0.64, +0.51] | 0.832 |
| ownership = Physician-owned | -7.90 | [-14.93, -0.86] | 0.028 |
| size_band = Q2 | -1.01 | [-1.58, -0.44] | < 0.001 |
| size_band = Q3 | -1.37 | [-2.05, -0.69] | < 0.001 |
| size_band = Q4 largest | -0.85 | [-1.48, -0.22] | 0.009 |
| star_rating_c | -2.13 | [-2.34, -1.92] | < 0.001 |
| rating_missing | -3.51 | [-8.89, +1.86] | 0.200 |
