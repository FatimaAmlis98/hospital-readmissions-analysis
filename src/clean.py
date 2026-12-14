"""Cleaning pipeline: raw CMS CSVs -> tidy, analysis-ready tables.

Every rule is applied by a small function and recorded in a log, which is
written to reports/cleaning_log.md with row counts before and after. A reviewer
can read the log and see exactly what happened to the data without opening code.

Outputs
  data/clean/hrrp_long.csv  one row per hospital x condition (HRRP measures)
  data/clean/hospitals.csv  one row per hospital, HRRP summary + hospital traits
  reports/cleaning_log.md
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
REPORTS = ROOT / "reports"

# Strings CMS uses for missing or suppressed values. "Too Few to Report" means
# fewer than 25 eligible discharges, so CMS suppresses the number for privacy
# and statistical reliability. We treat all of them as missing.
MISSING_TOKENS = ["Not Available", "N/A", "NA", "Too Few to Report", "Not Applicable", ""]

# HRRP measure codes -> readable condition names.
CONDITIONS = {
    "AMI": "Heart attack (AMI)",
    "HF": "Heart failure",
    "PN": "Pneumonia",
    "COPD": "COPD",
    "CABG": "Bypass surgery (CABG)",
    "HIP-KNEE": "Hip/knee replacement",
}


# --------------------------------------------------------------------------- #
# Logging helper
# --------------------------------------------------------------------------- #
@dataclass
class CleaningLog:
    entries: list[dict] = field(default_factory=list)

    def add(self, table: str, rule: str, before: int, after: int, why: str, detail: str = ""):
        self.entries.append(
            dict(table=table, rule=rule, before=before, after=after, why=why, detail=detail)
        )
        print(f"  [{table}] {rule}: {before:,} -> {after:,} rows {detail}")

    def to_markdown(self, sources: dict[str, str]) -> str:
        lines = [
            "# Cleaning log",
            "",
            "Generated automatically by `src/clean.py`. Each rule lists the row count "
            "before and after it ran, and why it exists.",
            "",
            "## Source files",
            "",
        ]
        lines += [f"- `{k}`: {v}" for k, v in sources.items()]
        lines += [
            "",
            "## Rules applied",
            "",
            "| # | Table | Rule | Rows before | Rows after | Change | Why | Detail |",
            "|---|---|---|---:|---:|---:|---|---|",
        ]
        for i, e in enumerate(self.entries, 1):
            delta = e["after"] - e["before"]
            lines.append(
                f"| {i} | {e['table']} | {e['rule']} | {e['before']:,} | {e['after']:,} | "
                f"{delta:+,} | {e['why']} | {e['detail']} |"
            )
        return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# Generic helpers
# --------------------------------------------------------------------------- #
def snake(name: str) -> str:
    """'Excess Readmission Ratio' -> 'excess_readmission_ratio'."""
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip()).strip("_").lower()
    return name


def find_col(df: pd.DataFrame, *patterns: str, required: bool = True) -> str | None:
    """Find a column by regex. CMS renames columns now and then between
    releases, so we match on patterns instead of hard-coding exact names."""
    for pat in patterns:
        for c in df.columns:
            if re.fullmatch(pat, c):
                return c
    if required:
        raise KeyError(f"No column matches {patterns}. Columns: {list(df.columns)}")
    return None


def standardize_id(s: pd.Series) -> pd.Series:
    """CMS Certification Numbers (CCN) are 6 characters, often with a leading
    zero (e.g. '010001'). Spreadsheet tools drop that zero, which breaks joins,
    so we keep IDs as text and left-pad to 6."""
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True).str.zfill(6)


def count_missing_tokens(df: pd.DataFrame) -> str:
    counts = {}
    for tok in MISSING_TOKENS:
        if tok == "":
            continue
        n = int((df == tok).sum().sum())
        if n:
            counts[tok] = n
    return ", ".join(f"'{k}': {v:,} cells" for k, v in counts.items()) or "none found"


# --------------------------------------------------------------------------- #
# HRRP table
# --------------------------------------------------------------------------- #
def clean_hrrp(path: Path, log: CleaningLog) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    n0 = len(df)
    df.columns = [snake(c) for c in df.columns]
    log.add("hrrp", "Load raw file, snake_case column names", n0, len(df),
            "Consistent names make code readable and robust to CMS renames.")

    tokens = count_missing_tokens(df)
    df = df.replace({t: np.nan for t in MISSING_TOKENS})
    log.add("hrrp", "Convert 'N/A' / 'Too Few to Report' / 'Not Available' to missing",
            n0, len(df), "Suppressed or unavailable values are not zeros.", tokens)

    id_col = find_col(df, r"facility_id", r"provider_id", r"ccn")
    df["facility_id"] = standardize_id(df[id_col])
    log.add("hrrp", "Standardize facility ID to 6-char text", n0, len(df),
            "Keeps leading zeros so the join to hospital info works.")

    measure = find_col(df, r"measure_name", r"measure_id")
    df["measure"] = df[measure].str.upper().str.strip()
    code = df["measure"].str.extract(r"READM-30-([A-Z\-]+?)-HRRP", expand=False)
    df["condition_code"] = code
    df["condition"] = code.map(CONDITIONS)
    unknown = int(df["condition"].isna().sum())
    log.add("hrrp", "Map measure code to condition name", n0, len(df),
            "Readable labels for charts.", f"{unknown} rows with unrecognized code")

    num_map = {
        "discharges": (r"number_of_discharges",),
        "err": (r"excess_readmission_ratio",),
        "predicted_rate": (r"predicted_readmission_rate",),
        "expected_rate": (r"expected_readmission_rate",),
        "readmissions": (r"number_of_readmissions",),
    }
    for new, pats in num_map.items():
        col = find_col(df, *pats, required=False)
        df[new] = pd.to_numeric(df[col], errors="coerce") if col else np.nan
    log.add("hrrp", "Convert discharges, ERR, predicted/expected rates, readmissions to numbers",
            n0, len(df), "They arrive as text; analysis needs numeric types.",
            f"ERR missing in {int(df['err'].isna().sum()):,} rows")

    for new, pat in (("start_date", r"start_date"), ("end_date", r"end_date")):
        col = find_col(df, pat, required=False)
        df[new] = pd.to_datetime(df[col], errors="coerce") if col else pd.NaT
    period = ""
    if df["start_date"].notna().any():
        period = f"{df['start_date'].min():%Y-%m-%d} to {df['end_date'].max():%Y-%m-%d}"
    log.add("hrrp", "Parse performance-period start/end dates", n0, len(df),
            "Documents which discharge period the ratios describe.", period)

    state_col = find_col(df, r"state")
    df["state"] = df[state_col].str.strip().str.upper()
    name_col = find_col(df, r"facility_name", r"hospital_name", required=False)
    df["facility_name"] = df[name_col].str.strip() if name_col else np.nan

    before = len(df)
    df = df[df["condition"].notna() & df["err"].notna()]
    log.add("hrrp", "Drop rows with no Excess Readmission Ratio or unknown condition",
            before, len(df),
            "ERR is the outcome; CMS suppresses it for low-volume hospitals. "
            "Imputing it would invent results.")

    before = len(df)
    df = df.drop_duplicates(subset=["facility_id", "condition_code"])
    log.add("hrrp", "Drop duplicate hospital x condition rows", before, len(df),
            "Each hospital should appear once per condition.")

    before = len(df)
    df = df[(df["err"] > 0) & (df["err"] < 5)]
    log.add("hrrp", "Drop impossible ERR values (<= 0 or >= 5)", before, len(df),
            "ERR is a ratio centered on 1; values outside (0, 5) are data errors.")

    # Outliers: flag, do not drop. Extreme ratios are real hospitals and are
    # exactly the ones a quality team wants to see. The tests used later are
    # rank-based, so they are not distorted by a few extreme values.
    by = df.groupby("condition_code")["err"]
    q1, q3 = by.transform(lambda s: s.quantile(0.25)), by.transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    df["outlier_iqr"] = (df["err"] < q1 - 1.5 * iqr) | (df["err"] > q3 + 1.5 * iqr)
    df["err_z"] = (df["err"] - by.transform("mean")) / by.transform("std")
    df["outlier_z"] = df["err_z"].abs() > 3
    log.add("hrrp", "Flag ERR outliers within each condition (IQR 1.5x and |z| > 3)",
            len(df), len(df),
            "Flagged, not removed: extreme hospitals are real and matter for targeting.",
            f"IQR flags: {int(df['outlier_iqr'].sum()):,}; z flags: {int(df['outlier_z'].sum()):,}")

    keep = ["facility_id", "facility_name", "state", "condition_code", "condition",
            "discharges", "readmissions", "err", "predicted_rate", "expected_rate",
            "start_date", "end_date", "outlier_iqr", "outlier_z", "err_z"]
    return df[keep].reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Hospital General Information table
# --------------------------------------------------------------------------- #
def ownership_group(s: pd.Series) -> pd.Series:
    """Collapse CMS's 12 ownership labels into analysis groups with enough
    hospitals per group to test."""
    s = s.fillna("")
    out = pd.Series("Other", index=s.index)
    out[s.str.startswith("Voluntary non-profit")] = "Non-profit"
    out[s.str.startswith("Government")] = "Government"
    out[s.eq("Proprietary")] = "For-profit"
    out[s.eq("Physician")] = "Physician-owned"
    out[s.isin(["Veterans Health Administration", "Department of Defense",
                "Tribal"])] = "Federal / Tribal"
    out[s.eq("")] = np.nan
    return out


def clean_general(path: Path, log: CleaningLog) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    n0 = len(df)
    df.columns = [snake(c) for c in df.columns]
    log.add("general_info", "Load raw file, snake_case column names", n0, len(df),
            "Consistent names.")

    tokens = count_missing_tokens(df)
    df = df.replace({t: np.nan for t in MISSING_TOKENS})
    log.add("general_info", "Convert 'Not Available' etc. to missing", n0, len(df),
            "Suppressed values are not zeros.", tokens)

    df["facility_id"] = standardize_id(df[find_col(df, r"facility_id", r"provider_id")])
    before = len(df)
    df = df.drop_duplicates(subset="facility_id")
    log.add("general_info", "Standardize facility ID, drop duplicate IDs", before, len(df),
            "One row per hospital.")

    out = pd.DataFrame({"facility_id": df["facility_id"]})
    out["hospital_type"] = df[find_col(df, r"hospital_type")]
    own_raw = df[find_col(df, r"hospital_ownership")]
    out["ownership_raw"] = own_raw
    out["ownership"] = ownership_group(own_raw)
    out["emergency_services"] = df[find_col(df, r"emergency_services")].map(
        {"Yes": True, "No": False, "Y": True, "N": False})
    out["star_rating"] = pd.to_numeric(df[find_col(df, r"hospital_overall_rating")],
                                       errors="coerce")
    worse = find_col(df, r"count_of_readm_measures_worse", required=False)
    better = find_col(df, r"count_of_readm_measures_better", required=False)
    total = find_col(df, r"readm_group_measure_count", required=False)
    out["readm_worse_count"] = pd.to_numeric(df[worse], errors="coerce") if worse else np.nan
    out["readm_better_count"] = pd.to_numeric(df[better], errors="coerce") if better else np.nan
    out["readm_measure_count"] = pd.to_numeric(df[total], errors="coerce") if total else np.nan
    log.add("general_info",
            "Keep hospital traits; group 12 ownership labels into 6 groups; convert rating and "
            "readmission-measure counts to numbers",
            len(df), len(out), "Small ownership categories cannot be tested on their own.",
            "; ".join(f"{k}: {v:,}" for k, v in out["ownership"].value_counts().items()))
    return out


# --------------------------------------------------------------------------- #
# Join and hospital-level summary
# --------------------------------------------------------------------------- #
def hospital_level(hrrp: pd.DataFrame, general: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    def summarize(g: pd.DataFrame) -> pd.Series:
        w = g["discharges"].fillna(0)
        err_w = np.average(g["err"], weights=w) if w.sum() > 0 else g["err"].mean()
        return pd.Series({
            "facility_name": g["facility_name"].iloc[0],
            "state": g["state"].iloc[0],
            "n_conditions": len(g),
            "total_discharges": g["discharges"].sum(min_count=1),
            "mean_err": err_w,
            "share_conditions_err_gt1": (g["err"] > 1).mean(),
            "any_outlier": bool(g["outlier_iqr"].any() or g["outlier_z"].any()),
        })

    hosp = (hrrp.groupby("facility_id")[[c for c in hrrp.columns if c != "facility_id"]]
            .apply(summarize).reset_index())
    log.add("hospitals", "Aggregate HRRP to one row per hospital (discharge-weighted mean ERR)",
            len(hrrp), len(hosp),
            "Hospital traits are hospital-level, so the outcome must be too. Weighting by "
            "discharges stops a 30-case condition from counting as much as a 900-case one.")

    before = len(hosp)
    merged = hosp.merge(general, on="facility_id", how="inner")
    log.add("hospitals", "Inner join to Hospital General Information on facility ID",
            before, len(merged), "Adds ownership, type, rating.",
            f"{before - len(merged):,} HRRP hospitals had no match")

    # Size proxy. The general-information file has no bed count, so we use
    # total HRRP discharges (Medicare volume for the six conditions) and cut it
    # into quartiles. ASSUMPTION: volume tracks hospital size reasonably well.
    n_nosize = int(merged["total_discharges"].isna().sum())
    merged["size_band"] = pd.qcut(
        merged["total_discharges"].rank(method="first"), 4,
        labels=["Q1 smallest", "Q2", "Q3", "Q4 largest"])

    # "Worse than national": CMS's own flag that at least one readmission
    # measure is statistically worse than the national rate.
    merged["worse_than_national"] = merged["readm_worse_count"].fillna(0) > 0
    # Our ratio-based flag: on balance more readmissions than expected.
    merged["err_above_1"] = merged["mean_err"] > 1
    log.add("hospitals", "Add size band (discharge-volume quartile) and 'worse than national' flags",
            len(merged), len(merged),
            "Size is a volume proxy (no bed count in file). Worse-than-national uses CMS's "
            "count of readmission measures worse than national.",
            f"worse than national: {int(merged['worse_than_national'].sum()):,} hospitals; "
            f"{n_nosize:,} hospitals have every discharge count suppressed by CMS, so no size band")
    return merged


def run(raw_dir: Path = RAW, clean_dir: Path = CLEAN, reports_dir: Path = REPORTS):
    clean_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    log = CleaningLog()
    print("Cleaning HRRP file...")
    hrrp = clean_hrrp(raw_dir / "hrrp.csv", log)
    print("Cleaning Hospital General Information file...")
    general = clean_general(raw_dir / "general_info.csv", log)
    print("Building hospital-level table...")
    hosp = hospital_level(hrrp, general, log)

    hrrp.to_csv(clean_dir / "hrrp_long.csv", index=False)
    hosp.to_csv(clean_dir / "hospitals.csv", index=False)

    sources = {}
    for name in ("hrrp", "general_info"):
        meta = raw_dir / f"{name}.meta.json"
        sources[f"{name}.csv"] = meta.read_text().replace("\n", " ") if meta.exists() else "local file"
    (reports_dir / "cleaning_log.md").write_text(log.to_markdown(sources), encoding="utf-8")
    print(f"Wrote {clean_dir / 'hrrp_long.csv'} ({len(hrrp):,} rows), "
          f"{clean_dir / 'hospitals.csv'} ({len(hosp):,} rows), reports/cleaning_log.md")
    return hrrp, hosp


if __name__ == "__main__":
    run()
