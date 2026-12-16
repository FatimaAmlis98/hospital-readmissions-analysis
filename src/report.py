"""Turn test results into the two written deliverables:

  reports/stats_summary.md      every test in one table, plus post-hoc and the adjusted model
  reports/auto_summary.md       machine-drafted brief, regenerated from the numbers on every run

reports/executive_summary.md is the analyst-edited one-pager. It was written from
auto_summary.md and stats_summary.md and is not overwritten by the pipeline, so
compare it with auto_summary.md after a rerun on newer CMS data.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def fmt_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def magnitude(name: str, v: float) -> str:
    """Conventional labels (Cohen; Tomczak & Tomczak 2014). Rules of thumb only."""
    a = abs(v)
    if name.startswith("Cramér"):
        cuts = (0.1, 0.3, 0.5)
    elif name.startswith("Epsilon"):
        cuts = (0.01, 0.08, 0.26)
    else:  # r, rho
        cuts = (0.1, 0.3, 0.5)
    return "negligible" if a < cuts[0] else "small" if a < cuts[1] else "medium" if a < cuts[2] else "large"


def conclusion(t: dict) -> str:
    sig = t["p_holm"] < 0.05
    mag = magnitude(t["effect_name"], t["effect"])
    base = {
        "T1": "Ownership type and being worse than national",
        "T2": "Readmission ratio across ownership types",
        "T3": "Hospital volume and being worse than national",
        "T4": "Readmission ratio across volume quartiles",
        "T5": "Readmission ratio across states",
        "T6": "Star rating and readmission ratio",
        "T7": "Emergency services and readmission ratio",
    }.get(t["id"], t["hypothesis"])
    if not sig:
        return f"{base}: no reliable difference after correction."
    direction = ""
    if t["id"] == "T6":
        direction = " (higher rating, lower ratio)" if t["effect"] < 0 else " (higher rating, higher ratio)"
    return f"{base}: real but {mag} association{direction}. {t['detail']}".strip()


def stats_markdown(res: dict) -> str:
    rows = []
    for t in res["tests"]:
        rows.append(
            f"| {t['id']} | {t['hypothesis']} | {t['test']} | {t['n']:,} | {t['statistic']:.3f} | "
            f"{fmt_p(t['p'])} | {fmt_p(t['p_holm'])} | {t['effect_name']} = {t['effect']:.3f} "
            f"[{t['ci_low']:.3f}, {t['ci_high']:.3f}] | {conclusion(t)} |"
        )
    lines = [
        "# Statistical test summary",
        "",
        "Unit: one hospital. Outcome: discharge-weighted mean Excess Readmission Ratio (ERR) across the six "
        "HRRP conditions, or CMS's 'worse than national' flag. Groups with fewer than 20 hospitals are left out. "
        "p (Holm) is corrected for running all tests in this table together. Effect sizes have 95% bootstrap CIs.",
        "",
        "| ID | Hypothesis (H1) | Test | n | Statistic | p | p (Holm) | Effect size [95% CI] | Plain-English conclusion |",
        "|---|---|---|---:|---:|---:|---:|---|---|",
        *rows,
        "",
        "## Assumption checks",
        "",
        *[f"- **{t['id']} ({t['test']})**: {t['assumption']}" for t in res["tests"]],
        "",
        "## Post-hoc pairwise comparisons (Mann-Whitney U, Holm-corrected within each family)",
        "",
        "Rank-biserial r > 0 means the first group tends to have *higher* readmission ratios.",
        "",
        "| Family | A | B | Median A | Median B | p (Holm) | r [95% CI] |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for _, r in res["posthoc"].iterrows():
        lines.append(f"| {r.family} | {r.group_a} | {r.group_b} | {r.median_a:.3f} | {r.median_b:.3f} | "
                     f"{fmt_p(r.p_holm)} | {r.rank_biserial:+.3f} [{r.ci_low:+.3f}, {r.ci_high:+.3f}] |")
    lines += [
        "",
        "## Adjusted model (OLS, HC3 robust standard errors)",
        "",
        f"Outcome: (ERR - 1) x 100, i.e. percent more readmissions than expected. {res['model_summary']}. "
        "Each coefficient is the difference in that outcome holding the other traits constant.",
        "",
        "| Term | Coef (pct points) | 95% CI | p |",
        "|---|---:|---|---:|",
    ]
    for _, r in res["model"].iterrows():
        lines.append(f"| {r.term} | {r.coef_pct_points:+.2f} | [{r.ci_low:+.2f}, {r.ci_high:+.2f}] | {fmt_p(r.p)} |")
    return "\n".join(lines) + "\n"


def executive_markdown(res: dict, hrrp: pd.DataFrame) -> str:
    hosp = res["hosp"]
    tests = {t["id"]: t for t in res["tests"]}
    n_h = len(hosp)
    share_worse = hosp["worse_than_national"].mean()
    share_above = (hosp["mean_err"] > 1).mean()

    own = tests["T1"]["_rates"]
    own_med = (hosp.groupby("ownership")["mean_err"].agg(["median", "size"])
               .query("size >= 20")["median"].sort_values(ascending=False))
    worst_own = own_med.index[0]  # highest median readmission ratio (T2)
    size = hosp.groupby("size_band", observed=True)["worse_than_national"].mean()
    size_med = hosp.groupby("size_band", observed=True)["mean_err"].median()
    st = (hosp.groupby("state").agg(med=("mean_err", "median"), n=("mean_err", "size"),
                                    worse=("worse_than_national", "sum"))
          .query("n >= 20").sort_values("med", ascending=False))
    top_states = st.head(5)
    cond = (hrrp.assign(above=hrrp["err"] > 1).groupby("condition")
            .agg(rate=("predicted_rate", "median"), excess=("readmissions", "sum"),
                 expected=("expected_rate", "median"), share=("above", "mean")))
    cond = cond.sort_values("rate", ascending=False)

    # Excess readmissions per condition: (ERR-1) * expected readmissions,
    # where expected readmissions ~ discharges * expected_rate / 100.
    h = hrrp.dropna(subset=["discharges", "expected_rate"]).copy()
    h["excess_n"] = (h["err"] - 1) * h["discharges"] * h["expected_rate"] / 100
    excess_pos = h[h["excess_n"] > 0].groupby("condition")["excess_n"].sum().sort_values(ascending=False)
    top_dec = hosp["mean_err"].quantile(0.9)
    top_dec_h = hosp[hosp["mean_err"] >= top_dec]
    h_top = h[h["facility_id"].isin(top_dec_h["facility_id"])]
    share_excess_top = h_top.loc[h_top["excess_n"] > 0, "excess_n"].sum() / max(h.loc[h["excess_n"] > 0, "excess_n"].sum(), 1)

    rho = tests["T6"]
    period = ""
    if "start_date" in hrrp and hrrp["start_date"].notna().any():
        period = f" Performance period: {str(hrrp['start_date'].min())[:10]} to {str(hrrp['end_date'].max())[:10]}."

    sig = lambda k: tests[k]["p_holm"] < 0.05  # noqa: E731
    findings = [
        f"**{share_worse:.0%} of {n_h:,} hospitals** have at least one readmission measure worse than the national "
        f"rate, and {share_above:.0%} readmit more patients than CMS expects overall (ERR > 1).",
        (f"**Ownership matters, modestly.** Share worse than national: "
         + "; ".join(f"{k} {v:.0%}" for k, v in own.items())
         + f" (Cramér's V = {tests['T1']['effect']:.2f}, Holm p {fmt_p(tests['T1']['p_holm'])}). "
         f"Median readmission ratio is highest for {worst_own} hospitals ({own_med.iloc[0]:.3f})."
         if sig("T1") else
         f"**Ownership is not a reliable signal** once tests are corrected (Holm p {fmt_p(tests['T1']['p_holm'])})."),
        (f"**Volume matters.** The largest-volume quartile is worse than national {size.iloc[-1]:.0%} of the time vs "
         f"{size.iloc[0]:.0%} for the smallest (median ERR {size_med.iloc[-1]:.3f} vs {size_med.iloc[0]:.3f}). "
         "Part of this is statistical: small hospitals rarely have enough cases to be flagged."
         if sig("T3") or sig("T4") else
         "**Hospital volume shows no reliable association** with readmission performance."),
        (f"**Geography matters.** Highest median ratios: "
         + ", ".join(f"{s} ({r.med:.3f})" for s, r in top_states.iterrows())
         + f" (epsilon² = {tests['T5']['effect']:.3f}).") if sig("T5") else
        "**State differences are not reliable** after correction.",
        (f"**Quality travels together.** Better star ratings go with lower readmission ratios: Spearman rho = "
         f"{rho['effect']:.2f} [{rho['ci_low']:.2f}, {rho['ci_high']:.2f}]." if sig("T6") and rho["effect"] < 0 else
         f"**Star rating** and readmission ratio: Spearman rho = {rho['effect']:.2f} "
         f"[{rho['ci_low']:.2f}, {rho['ci_high']:.2f}], Holm p {fmt_p(rho['p_holm'])}."),
    ]

    recs = [
        ("Concentrate on the top decile of hospitals, not the average one",
         f"The {len(top_dec_h):,} hospitals with the highest ratios (ERR >= {top_dec:.3f}) account for about "
         f"{share_excess_top:.0%} of all estimated excess readmissions. A targeted program (transition-of-care "
         "nurses, post-discharge calls within 72 hours, medication reconciliation) at these sites reaches the most "
         "avoidable readmissions per dollar. Evidence: `reports/stats_summary.md` T2/T4, chart 01."),
        (f"Lead with {excess_pos.index[0]} and {excess_pos.index[1]}",
         f"These conditions carry the most estimated excess readmissions ({excess_pos.iloc[0]:,.0f} and "
         f"{excess_pos.iloc[1]:,.0f} per performance period). Condition-specific bundles (discharge education, "
         "early follow-up visit, home monitoring for heart failure) give the biggest lift. Evidence: charts 02 and 03."),
        ("Use state and ownership to choose regions and partners",
         (f"Start in {', '.join(top_states.index[:3])}, where median ratios are highest. " if sig("T5") else
          "State differences are not reliable, so choose regions by where top-decile hospitals cluster. ")
         + (f"Within those regions, look first at {worst_own} hospitals, which have the highest median "
            "readmission ratio. " if sig("T2") else "Ownership is not a reliable signal, so do not target by ownership. ")
         + ("Pair struggling hospitals with high-star peers for learning collaboratives, since star rating and "
            "readmissions move together. " if sig("T6") and rho["effect"] < 0 else "")
         + "Evidence: T1, T5, T6 and the adjusted model."),
    ]
    drivers = [name for name, ok in (("condition", True), ("state", sig("T5")),
                                     ("volume", sig("T3") or sig("T4")),
                                     ("ownership", sig("T1") or sig("T2"))) if ok]

    lines = [
        "# Hospital readmissions: where should quality-improvement resources go?",
        "",
        f"*Executive summary. Data: CMS Hospital Readmissions Reduction Program and Hospital General Information "
        f"files.{period} Full method and numbers: [stats_summary.md](stats_summary.md), "
        f"[EDA notebook](../notebooks/01_eda.ipynb), [stats notebook](../notebooks/02_statistical_tests.ipynb).*",
        "",
        "## Bottom line",
        "",
        f"Excess readmissions are concentrated, not spread evenly. A tenth of hospitals produce about "
        f"{share_excess_top:.0%} of the estimated excess, and the gaps line up with "
        f"{', '.join(drivers[:-1]) + ' and ' + drivers[-1] if len(drivers) > 1 else drivers[0]}. "
        "Target those hospitals and conditions first.",
        "",
        "## Key findings",
        "",
        *[f"{i}. {f}" for i, f in enumerate(findings, 1)],
        "",
        "## Recommendations",
        "",
        *[f"{i}. **{t}.** {b}" for i, (t, b) in enumerate(recs, 1)],
        "",
        "## Limitations",
        "",
        "- **Observational, not causal.** These are associations. Ownership or size may stand in for things the "
        "data does not have (patient income, rurality, teaching status, staffing).",
        "- **No patient-level data.** CMS publishes risk-adjusted hospital-level ratios only, so we cannot model "
        "individual patients or check CMS's risk adjustment.",
        "- **Medicare fee-for-service only, six conditions.** Results do not describe all patients or conditions.",
        "- **Suppression.** Hospitals with fewer than 25 cases for a condition have no ratio, so small hospitals "
        "are under-represented and rarely flagged 'worse than national'.",
        "- **Size is a proxy.** The file has no bed count; we use Medicare discharge volume for these conditions.",
        "- **Many comparisons.** p-values are Holm-corrected, but effect sizes are mostly small: statistically "
        "real does not mean large.",
        "",
    ]
    return "\n".join(lines)


def run(res: dict, hrrp: pd.DataFrame, reports_dir: Path = REPORTS) -> None:
    (reports_dir / "stats_summary.md").write_text(stats_markdown(res), encoding="utf-8")
    (reports_dir / "auto_summary.md").write_text(executive_markdown(res, hrrp), encoding="utf-8")
    print("Wrote reports/stats_summary.md and reports/auto_summary.md")
