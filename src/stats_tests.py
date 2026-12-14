"""Statistical tests: which hospital characteristics go with higher readmissions?

Unit of analysis: one hospital. Outcome: the discharge-weighted mean Excess
Readmission Ratio (ERR). ERR = predicted / expected readmissions, so 1.00 means
"as many readmissions as CMS expects for this patient mix", 1.10 means 10% more.

Why non-parametric tests? ERR is a skewed ratio with heavy tails (see the EDA
notebook), and group sizes are very unequal. Rank-based tests (Mann-Whitney U,
Kruskal-Wallis) do not assume normality and are not pulled around by the
outliers we flagged but kept.

Every test reports: statistic, raw p-value, Holm-adjusted p-value, an effect
size with a 95% bootstrap confidence interval, and an assumption check.
"""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
REPORTS = ROOT / "reports"
RNG = np.random.default_rng(42)
N_BOOT = 2000
MIN_GROUP = 20  # groups smaller than this are excluded from tests (too noisy)


# --------------------------------------------------------------------------- #
# Effect sizes
# --------------------------------------------------------------------------- #
def cramers_v(table: np.ndarray) -> float:
    chi2 = stats.chi2_contingency(table, correction=False)[0]
    n = table.sum()
    k = min(table.shape) - 1
    return float(np.sqrt(chi2 / (n * k))) if n and k else np.nan


def rank_biserial(x: np.ndarray, y: np.ndarray) -> float:
    """r = 2*U/(n1*n2) - 1. Positive means x tends to be larger than y.
    Equivalent to (P(x>y) - P(x<y))."""
    u = stats.mannwhitneyu(x, y, alternative="two-sided").statistic
    return float(2 * u / (len(x) * len(y)) - 1)


def epsilon_squared(h: float, n: int) -> float:
    """Effect size for Kruskal-Wallis: share of rank variance explained."""
    return float(h / ((n ** 2 - 1) / (n + 1)))


def boot_ci(fn, *arrays, n_boot: int = N_BOOT) -> tuple[float, float]:
    """Percentile bootstrap CI, resampling each group independently."""
    vals = []
    for _ in range(n_boot):
        res = [a[RNG.integers(0, len(a), len(a))] for a in arrays]
        try:
            vals.append(fn(*res))
        except ValueError:
            continue
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return float(lo), float(hi)


def median_ci(x: np.ndarray) -> tuple[float, float]:
    return boot_ci(np.median, np.asarray(x))


# --------------------------------------------------------------------------- #
# Tests
# --------------------------------------------------------------------------- #
def chi_square(df: pd.DataFrame, group: str, flag: str, label: str) -> dict:
    d = df[[group, flag]].dropna()
    counts = d[group].value_counts()
    d = d[d[group].isin(counts[counts >= MIN_GROUP].index)]
    table = pd.crosstab(d[group], d[flag])
    chi2, p, dof, expected = stats.chi2_contingency(table.values, correction=False)
    min_exp = expected.min()
    assumption = (f"Min expected count {min_exp:.1f} "
                  f"({'OK, all >= 5' if min_exp >= 5 else 'VIOLATED, use with caution'}); "
                  "hospitals assumed independent.")

    # Bootstrap Cramér's V by resampling hospitals.
    arr = d.to_numpy()
    def v_of(idx_arr):
        t = pd.crosstab(idx_arr[:, 0], idx_arr[:, 1]).values
        return cramers_v(t) if t.shape[0] > 1 and t.shape[1] > 1 else np.nan
    boots = [v_of(arr[RNG.integers(0, len(arr), len(arr))]) for _ in range(N_BOOT)]
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])

    rates = d.groupby(group)[flag].mean().sort_values(ascending=False)
    rate_txt = "; ".join(f"{k}: {v:.0%}" for k, v in rates.items())
    return dict(
        id=label, hypothesis=f"Share of hospitals '{flag}' differs by {group}",
        test="Chi-square test of independence", n=len(d), statistic=chi2, dof=dof, p=p,
        effect_name="Cramér's V", effect=cramers_v(table.values), ci_low=lo, ci_high=hi,
        assumption=assumption, detail=rate_txt,
        _table=table, _rates=rates,
    )


def kruskal(df: pd.DataFrame, group: str, label: str, outcome: str = "mean_err") -> dict:
    d = df[[group, outcome]].dropna()
    counts = d[group].value_counts()
    keep = counts[counts >= MIN_GROUP].index
    d = d[d[group].isin(keep)]
    groups = {k: g[outcome].to_numpy() for k, g in d.groupby(group, observed=True)}
    h, p = stats.kruskal(*groups.values())
    n = len(d)
    eps = epsilon_squared(h, n)
    lo, hi = boot_ci(lambda *gs: epsilon_squared(stats.kruskal(*gs)[0], sum(map(len, gs))),
                     *groups.values(), n_boot=500)
    # Assumption check: KW compares mean ranks; reading it as a difference in
    # *medians* requires similar distribution shapes. Brown-Forsythe (Levene
    # with median centering) tests whether spreads differ.
    lev_p = stats.levene(*groups.values(), center="median").pvalue
    assumption = (f"Independent hospitals; ordinal outcome OK. Spread similar across groups? "
                  f"Brown-Forsythe p={lev_p:.3g} "
                  f"({'yes' if lev_p >= 0.05 else 'no, so read as stochastic dominance, not a pure median shift'}).")
    meds = {k: np.median(v) for k, v in groups.items()}
    detail = "; ".join(f"{k}: median {m:.3f} (n={len(groups[k])})"
                       for k, m in sorted(meds.items(), key=lambda kv: -kv[1]))
    return dict(
        id=label, hypothesis=f"Readmission ratio distribution differs by {group}",
        test="Kruskal-Wallis H", n=n, statistic=h, dof=len(groups) - 1, p=p,
        effect_name="Epsilon²", effect=eps, ci_low=lo, ci_high=hi,
        assumption=assumption, detail=detail, _groups=groups,
    )


def pairwise_mwu(groups: dict[str, np.ndarray], family: str) -> pd.DataFrame:
    """Post-hoc pairwise Mann-Whitney U with Holm correction, plus
    rank-biserial r and a bootstrap 95% CI."""
    rows = []
    for a, b in combinations(groups, 2):
        x, y = groups[a], groups[b]
        u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
        r = rank_biserial(x, y)
        lo, hi = boot_ci(rank_biserial, x, y, n_boot=500)
        rows.append(dict(family=family, group_a=a, group_b=b, n_a=len(x), n_b=len(y),
                         median_a=np.median(x), median_b=np.median(y), U=u, p=p,
                         rank_biserial=r, ci_low=lo, ci_high=hi))
    out = pd.DataFrame(rows)
    if len(out):
        out["p_holm"] = multipletests(out["p"], method="holm")[1]
    return out


def mann_whitney(df: pd.DataFrame, flag: str, label: str, outcome: str = "mean_err") -> dict:
    d = df[[flag, outcome]].dropna()
    x = d.loc[d[flag].astype(bool), outcome].to_numpy()
    y = d.loc[~d[flag].astype(bool), outcome].to_numpy()
    u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
    r = rank_biserial(x, y)
    lo, hi = boot_ci(rank_biserial, x, y)
    lev_p = stats.levene(x, y, center="median").pvalue
    return dict(
        id=label, hypothesis=f"Readmission ratio differs between {flag} = Yes vs No",
        test="Mann-Whitney U", n=len(d), statistic=u, dof=np.nan, p=p,
        effect_name="Rank-biserial r", effect=r, ci_low=lo, ci_high=hi,
        assumption=(f"Independent groups; Brown-Forsythe p={lev_p:.3g} for equal spread. "
                    f"Small group n={min(len(x), len(y))}."),
        detail=f"Yes: median {np.median(x):.3f} (n={len(x)}); No: median {np.median(y):.3f} (n={len(y)})",
    )


def spearman(df: pd.DataFrame, x: str, label: str, outcome: str = "mean_err") -> dict:
    d = df[[x, outcome]].dropna()
    rho, p = stats.spearmanr(d[x], d[outcome])
    arr = d.to_numpy()
    boots = []
    for _ in range(N_BOOT):
        s = arr[RNG.integers(0, len(arr), len(arr))]
        boots.append(stats.spearmanr(s[:, 0], s[:, 1])[0])
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    return dict(
        id=label, hypothesis=f"Readmission ratio is monotonically related to {x}",
        test="Spearman rank correlation", n=len(d), statistic=rho, dof=np.nan, p=p,
        effect_name="Spearman rho", effect=rho, ci_low=lo, ci_high=hi,
        assumption="Monotonic (not necessarily linear) relationship; independent hospitals.",
        detail="",
    )


def adjusted_model(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Multivariable OLS on ERR with robust (HC3) standard errors.

    Why: the one-at-a-time tests above can be confounded (e.g. if for-profit
    hospitals cluster in certain states). This model estimates each trait's
    association holding the others constant. It is still observational."""
    d = df.dropna(subset=["mean_err", "ownership", "size_band"]).copy()
    counts = d["ownership"].value_counts()
    d = d[d["ownership"].isin(counts[counts >= MIN_GROUP].index)]
    d["size_band"] = d["size_band"].astype(str)
    d["star_rating_c"] = d["star_rating"].fillna(d["star_rating"].median())
    d["rating_missing"] = d["star_rating"].isna().astype(int)
    d["err_pct"] = (d["mean_err"] - 1) * 100  # percentage points vs expected
    formula = ("err_pct ~ C(ownership, Treatment('Non-profit')) + "
               "C(size_band, Treatment('Q1 smallest')) + star_rating_c + rating_missing")
    m = smf.ols(formula, data=d).fit(cov_type="HC3")
    ci = m.conf_int()
    tab = pd.DataFrame({"coef_pct_points": m.params, "ci_low": ci[0], "ci_high": ci[1],
                        "p": m.pvalues}).reset_index().rename(columns={"index": "term"})
    tab["term"] = (tab["term"].str.replace(r"C\((\w+), Treatment\('[^']+'\)\)\[T\.", r"\1 = ", regex=True)
                   .str.replace("]", "", regex=False))
    summary = f"n={int(m.nobs)}, R²={m.rsquared:.3f}, reference: Non-profit, Q1 smallest"
    return tab, summary


# --------------------------------------------------------------------------- #
# Run everything
# --------------------------------------------------------------------------- #
def run(clean_dir: Path = CLEAN, reports_dir: Path = REPORTS) -> dict:
    hosp = pd.read_csv(clean_dir / "hospitals.csv", dtype={"facility_id": str})
    hosp["size_band"] = pd.Categorical(hosp["size_band"],
                                       ["Q1 smallest", "Q2", "Q3", "Q4 largest"], ordered=True)
    # Region-level grouping: states with at least MIN_GROUP hospitals.
    tests = [
        chi_square(hosp, "ownership", "worse_than_national", "T1"),
        kruskal(hosp, "ownership", "T2"),
        chi_square(hosp, "size_band", "worse_than_national", "T3"),
        kruskal(hosp, "size_band", "T4"),
        kruskal(hosp, "state", "T5"),
        spearman(hosp, "star_rating", "T6"),
    ]
    if hosp["emergency_services"].nunique() == 2 and hosp["emergency_services"].value_counts().min() >= 10:
        tests.append(mann_whitney(hosp, "emergency_services", "T7"))

    p_holm = multipletests([t["p"] for t in tests], method="holm")[1]
    for t, ph in zip(tests, p_holm):
        t["p_holm"] = ph
        t["significant"] = ph < 0.05

    posthoc = pd.concat([
        pairwise_mwu(tests[1]["_groups"], "ownership"),
        pairwise_mwu(tests[3]["_groups"], "size_band"),
    ], ignore_index=True)

    model_tab, model_summary = adjusted_model(hosp)

    public = [{k: v for k, v in t.items() if not k.startswith("_")} for t in tests]
    summary = pd.DataFrame(public)
    reports_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(reports_dir / "stats_summary.csv", index=False)
    posthoc.to_csv(reports_dir / "posthoc_pairwise.csv", index=False)
    model_tab.to_csv(reports_dir / "adjusted_model.csv", index=False)
    return dict(tests=tests, summary=summary, posthoc=posthoc,
                model=model_tab, model_summary=model_summary, hosp=hosp)


if __name__ == "__main__":
    res = run()
    pd.set_option("display.width", 200)
    print(res["summary"][["id", "test", "n", "statistic", "p", "p_holm", "effect_name", "effect"]])
