"""Exploratory charts (Plotly). Each function returns a figure so the notebook
can show it inline and run_all.py can save it to reports/figures/.

Why these charts: before testing anything we need to see (1) how the outcome is
distributed, which decides parametric vs non-parametric tests, and (2) whether
the groups we plan to compare actually look different.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
FIGS = ROOT / "reports" / "figures"

TEMPLATE = "plotly_white"
ACCENT = "#2a6f97"
WARN = "#c8553d"
SIZE_ORDER = ["Q1 smallest", "Q2", "Q3", "Q4 largest"]


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    hrrp = pd.read_csv(CLEAN / "hrrp_long.csv", dtype={"facility_id": str})
    hosp = pd.read_csv(CLEAN / "hospitals.csv", dtype={"facility_id": str})
    return hrrp, hosp


def _style(fig: go.Figure, title: str, subtitle: str = "") -> go.Figure:
    text = f"<b>{title}</b>" + (f"<br><span style='font-size:13px;color:#555'>{subtitle}</span>" if subtitle else "")
    fig.update_layout(template=TEMPLATE, title=dict(text=text, x=0.01),
                      font=dict(family="Arial", size=13), margin=dict(t=90, l=60, r=30, b=50))
    return fig


def err_distribution(hosp: pd.DataFrame) -> go.Figure:
    fig = px.histogram(hosp, x="mean_err", nbins=60, color_discrete_sequence=[ACCENT])
    fig.add_vline(x=1.0, line_dash="dash", line_color=WARN,
                  annotation_text="1.00 = as expected", annotation_position="top right")
    fig.update_xaxes(title="Hospital excess readmission ratio (discharge-weighted)")
    fig.update_yaxes(title="Hospitals")
    skew = hosp["mean_err"].skew()
    return _style(fig, "Most hospitals sit near 1.00, with a long tail of high readmitters",
                  f"n={len(hosp):,} hospitals, skewness {skew:.2f}")


def condition_rates(hrrp: pd.DataFrame) -> go.Figure:
    order = hrrp.groupby("condition")["predicted_rate"].median().sort_values().index
    fig = px.box(hrrp, x="predicted_rate", y="condition", category_orders={"condition": list(order)},
                 color_discrete_sequence=[ACCENT], points=False)
    fig.update_xaxes(title="Predicted 30-day readmission rate (%)")
    fig.update_yaxes(title="")
    return _style(fig, "Readmission rates vary most by condition",
                  "Hospital-level predicted 30-day readmission rate, by HRRP condition")


def condition_share_above(hrrp: pd.DataFrame) -> go.Figure:
    s = (hrrp.assign(above=hrrp["err"] > 1).groupby("condition")
         .agg(share=("above", "mean"), n=("above", "size")).sort_values("share").reset_index())
    fig = px.bar(s, x="share", y="condition", orientation="h", text=s["share"].map("{:.0%}".format),
                 color_discrete_sequence=[ACCENT], hover_data={"n": True})
    fig.update_xaxes(title="Share of hospitals with ERR > 1", tickformat=".0%")
    fig.update_yaxes(title="")
    return _style(fig, "Share of hospitals readmitting more than expected, by condition")


def state_map(hosp: pd.DataFrame) -> go.Figure:
    s = hosp.groupby("state").agg(median_err=("mean_err", "median"), n=("mean_err", "size"),
                                  share_worse=("worse_than_national", "mean")).reset_index()
    fig = px.choropleth(s, locations="state", locationmode="USA-states", scope="usa",
                        color="median_err", color_continuous_scale="RdBu_r",
                        color_continuous_midpoint=1.0, hover_data={"n": True, "share_worse": ":.0%"})
    fig.update_coloraxes(colorbar_title="Median ERR")
    return _style(fig, "Readmission performance by state",
                  "Median hospital excess readmission ratio; red = more readmissions than expected")


def state_bar(hosp: pd.DataFrame, min_n: int = 20, top: int = 15) -> go.Figure:
    s = (hosp.groupby("state").agg(median_err=("mean_err", "median"), n=("mean_err", "size"))
         .query("n >= @min_n").sort_values("median_err", ascending=False).head(top).reset_index())
    fig = px.bar(s.sort_values("median_err"), x="median_err", y="state", orientation="h",
                 text=s.sort_values("median_err")["median_err"].map("{:.3f}".format),
                 color_discrete_sequence=[WARN], hover_data={"n": True})
    fig.add_vline(x=1.0, line_dash="dash", line_color="#333")
    fig.update_xaxes(title="Median hospital ERR", range=[0.95, max(1.06, s["median_err"].max() + 0.01)])
    fig.update_yaxes(title="")
    return _style(fig, f"States with the highest median readmission ratio (top {top})",
                  f"States with at least {min_n} hospitals")


def by_group_box(hosp: pd.DataFrame, group: str, title: str, order=None) -> go.Figure:
    d = hosp.dropna(subset=[group])
    if order is None:
        order = list(d.groupby(group)["mean_err"].median().sort_values(ascending=False).index)
    counts = d[group].value_counts()
    fig = px.box(d, x=group, y="mean_err", category_orders={group: order},
                 color_discrete_sequence=[ACCENT], points=False)
    fig.add_hline(y=1.0, line_dash="dash", line_color=WARN)
    fig.update_xaxes(title="", ticktext=[f"{g}<br>n={counts.get(g, 0):,}" for g in order], tickvals=order)
    fig.update_yaxes(title="Hospital ERR")
    return _style(fig, title)


def worse_share_bar(hosp: pd.DataFrame, group: str, title: str, order=None) -> go.Figure:
    s = hosp.dropna(subset=[group]).groupby(group, observed=True)["worse_than_national"].agg(["mean", "size"]).reset_index()
    if order is not None:
        s[group] = pd.Categorical(s[group], order, ordered=True)
        s = s.sort_values(group)
    else:
        s = s.sort_values("mean", ascending=False)
    fig = px.bar(s, x=group, y="mean", text=s["mean"].map("{:.0%}".format),
                 color_discrete_sequence=[WARN], hover_data={"size": True})
    fig.update_yaxes(title="Share of hospitals worse than national", tickformat=".0%")
    fig.update_xaxes(title="")
    return _style(fig, title, "At least one readmission measure statistically worse than the national rate")


def star_rating_box(hosp: pd.DataFrame) -> go.Figure:
    d = hosp.dropna(subset=["star_rating"]).copy()
    d["stars"] = d["star_rating"].astype(int).astype(str) + "★"
    return by_group_box(d, "stars", "Higher star ratings go with lower readmission ratios",
                        order=["1★", "2★", "3★", "4★", "5★"])


def all_figures(hrrp: pd.DataFrame, hosp: pd.DataFrame) -> dict[str, go.Figure]:
    return {
        "01_err_distribution": err_distribution(hosp),
        "02_condition_rates": condition_rates(hrrp),
        "03_condition_share_above": condition_share_above(hrrp),
        "04_state_map": state_map(hosp),
        "05_state_top": state_bar(hosp),
        "06_ownership_box": by_group_box(hosp, "ownership", "Readmission ratio by ownership type"),
        "07_ownership_worse": worse_share_bar(hosp, "ownership", "Worse-than-national hospitals by ownership"),
        "08_size_box": by_group_box(hosp, "size_band", "Readmission ratio by hospital volume quartile",
                                    order=SIZE_ORDER),
        "09_size_worse": worse_share_bar(hosp, "size_band", "Worse-than-national hospitals by volume quartile",
                                         order=SIZE_ORDER),
        "10_star_rating": star_rating_box(hosp),
    }


def save_all(figs: dict[str, go.Figure], out: Path = FIGS, png: bool = True) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, fig in figs.items():
        fig.write_html(out / f"{name}.html", include_plotlyjs="cdn")
        if png:
            try:
                fig.write_image(out / f"{name}.png", width=1000, height=560, scale=1.5)
            except Exception as exc:  # kaleido missing or broken: HTML still saved
                print(f"  (PNG export skipped for {name}: {exc.__class__.__name__})")
    print(f"Saved {len(figs)} charts to {out}")


if __name__ == "__main__":
    h, H = load()
    save_all(all_figures(h, H))
