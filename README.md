# Hospital Readmissions: Which Hospitals Readmit Too Many Patients, and Where Should Help Go?

https://fatimaamlis98.github.io/hospital-readmissions-analysis/

[![tests](https://github.com/FatimaAmlis98/hospital-readmissions-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/FatimaAmlis98/hospital-readmissions-analysis/actions/workflows/tests.yml)
[![site](https://img.shields.io/badge/site-live-1a4e8a)](https://fatimaamlis98.github.io/hospital-readmissions-analysis/)
![Python](https://img.shields.io/badge/Python-3.12-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Key finding:** across 2,804 US hospitals, excess readmissions are concentrated. The worst 10% of hospitals
> produce about **41% of all estimated excess readmissions**, and heart failure and pneumonia account for 77% of
> it. A hospital's **star rating** (rho = -0.42) and **state** explain far more of the gap than ownership or size.
> Quality-improvement money should go to specific low-rated hospitals and to heart failure and pneumonia care, not be
> spread across hospital categories. Full brief: [`reports/executive_summary.md`](reports/executive_summary.md).

An end-to-end healthcare analytics project on public CMS Hospital Compare data: automated download, a logged
cleaning pipeline, Plotly exploratory analysis, non-parametric hypothesis tests with effect sizes and confidence
intervals, and a one-page executive brief with recommendations.

**Business question:** *Which hospital characteristics are associated with higher readmission rates, and where
should quality-improvement resources go?*

## Charts

**[Browse the interactive charts and findings →](https://fatimaamlis98.github.io/hospital-readmissions-analysis/)**

| | |
|---|---|
| ![Distribution of readmission ratios](reports/figures/01_err_distribution.png) | ![Readmission rates by condition](reports/figures/02_condition_rates.png) |
| ![Worse than national by ownership](reports/figures/07_ownership_worse.png) | ![Readmission ratio by volume](reports/figures/08_size_box.png) |
| ![Top states](reports/figures/05_state_top.png) | ![Star rating vs readmissions](reports/figures/10_star_rating.png) |

Interactive versions (HTML) of all 10 charts are in [`reports/figures/`](reports/figures/).

## Reproduce in one command

```bash
pip install -r requirements.txt
python run_all.py
```

That downloads the latest CMS files, cleans them, makes the charts, runs the tests, writes the reports and
executes both notebooks. About 2 to 4 minutes on a laptop. Use `python run_all.py --skip-download` to rerun on
files you already have, and `python -m pytest -q` to run the smoke test. If CMS blocks the automatic download,
save the two CSVs from the dataset pages (Download button) into your Downloads folder and the script picks them up.

## Deliverables

| File | What it is |
|---|---|
| [`reports/executive_summary.md`](reports/executive_summary.md) | One-page brief: findings, 3 recommendations, limitations |
| [`reports/auto_summary.md`](reports/auto_summary.md) | Machine-drafted brief, regenerated on every run (compare after a data refresh) |
| [`reports/stats_summary.md`](reports/stats_summary.md) | Every test: hypothesis, statistic, p, Holm p, effect size + 95% CI, conclusion; post-hoc pairs; adjusted model |
| [`reports/cleaning_log.md`](reports/cleaning_log.md) | Every cleaning rule with row counts before and after |
| [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb) | Exploratory analysis with Plotly |
| [`notebooks/02_statistical_tests.ipynb`](notebooks/02_statistical_tests.ipynb) | Tests, assumptions, contingency tables, adjusted model |

## Data

| CMS dataset | ID | Grain | Used for |
|---|---|---|---|
| Hospital Readmissions Reduction Program | `9n3s-kdb3` | hospital x condition | Excess Readmission Ratio (outcome), discharges, predicted/expected rates |
| Hospital General Information | `xubh-q36u` | hospital | Ownership, type, emergency services, star rating, readmission measures worse than national |

Run used here: HRRP FY2026 (discharges July 2021 to June 2024) and Hospital General Information (October 2026).
Source: [CMS Provider Data Catalog](https://data.cms.gov/provider-data/). `src/download.py` asks the CMS API for
each dataset's current file, so the project picks up new releases. Raw files are not committed.

**Outcome: Excess Readmission Ratio (ERR).** Predicted / expected 30-day readmissions for a hospital's own,
risk-adjusted patient mix. 1.00 = as expected, 1.10 = 10% more than expected. Conditions: heart attack, heart
failure, pneumonia, COPD, bypass surgery, hip/knee replacement. Each hospital's ERR is averaged across its
conditions, weighted by discharges.

## Method

1. **Download** (`src/download.py`): resolves the current CSV URL from the CMS metastore API and saves a
   provenance record (`*.meta.json`).
2. **Clean** (`src/clean.py`): snake_case columns; `N/A`, `Not Available`, `Too Few to Report` -> missing;
   facility IDs kept as 6-character text (leading zeros); numeric and date conversion; drop rows with no ERR
   (suppressed, never imputed); de-duplicate; drop impossible ratios; **flag, not drop**, outliers by IQR and
   z-score within each condition; aggregate to one row per hospital; join hospital traits. Every step goes to
   `reports/cleaning_log.md`.
3. **Explore** (`src/eda.py`, notebook 01): outcome distribution, condition, state map, ownership, size, star rating.
4. **Test** (`src/stats_tests.py`, notebook 02):
   - Chi-square: "worse than national" vs ownership and vs size, with Cramér's V
   - Kruskal-Wallis: ERR across ownership, size, state, with epsilon²; pairwise Mann-Whitney U post-hoc with
     rank-biserial r
   - Spearman: star rating vs ERR; Mann-Whitney: emergency services yes/no
   - 95% bootstrap CIs for every effect size; Holm correction across tests and within each post-hoc family
   - Assumption checks: expected cell counts, Brown-Forsythe spread test, independence
   - Adjusted OLS model (HC3 robust errors) to separate overlapping traits
5. **Report** (`src/report.py`): writes the summary table and executive brief from the results.

**Why non-parametric tests?** ERR is skewed with heavy tails and group sizes are very unequal. Rank-based tests
do not assume normality and are not driven by the outliers we chose to keep.

## Assumptions and limitations

- **Size proxy:** the CMS file has no bed count. Hospital size = quartile of Medicare discharges across the six
  conditions.
- **"Worse than national"** = CMS's count of readmission measures statistically worse than the national rate > 0.
- **Observational data, no causal claims.** Traits may stand in for unmeasured factors (patient income,
  rurality, teaching status, staffing).
- **No patient-level detail.** Only CMS's risk-adjusted hospital ratios are public.
- **Medicare fee-for-service, six conditions only**; small hospitals are under-represented because CMS
  suppresses ratios under 25 cases.

## Repository layout

```
data/raw/        downloaded CSVs (git-ignored) + provenance JSON
data/clean/      analysis-ready tables (git-ignored, rebuilt by run_all.py)
notebooks/       01_eda.ipynb, 02_statistical_tests.ipynb
src/             download.py, clean.py, eda.py, stats_tests.py, report.py
reports/         executive_summary.md, stats_summary.md, cleaning_log.md, figures/
tests/           smoke test on fake CMS-shaped data (runs in CI)
run_all.py       one-command pipeline
```

## Tools

Python, pandas, SciPy, statsmodels, Plotly, Jupyter.

## Licence

Code: [MIT](LICENSE). Data: CMS Provider Data Catalog (US government public data); raw files are downloaded, not redistributed.
