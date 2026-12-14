"""Smoke test: run cleaning + statistics on a small FAKE dataset shaped like the
CMS files. It checks the code runs and the cleaning rules behave; it says
nothing about real hospitals.  Run with:  python -m pytest -q
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import clean, stats_tests  # noqa: E402

CODES = ["AMI", "HF", "PN", "COPD", "CABG", "HIP-KNEE"]
OWN = ["Voluntary non-profit - Private", "Proprietary", "Government - Local", "Physician"]


def fake_cms(raw: Path, n: int = 400, seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    ids = [f"{i:06d}" for i in range(10001, 10001 + n)]
    states = rng.choice(["TX", "CA", "NY", "FL"], n)
    rows = []
    for fid, st in zip(ids, states):
        for c in CODES:
            disch = rng.integers(10, 900)
            err = "N/A" if disch < 25 else f"{rng.lognormal(0, 0.06):.4f}"
            rows.append({"Facility Name": f"Hospital {fid}", "Facility ID": fid.lstrip("0"), "State": st,
                         "Measure Name": f"READM-30-{c}-HRRP",
                         "Number of Discharges": str(disch) if disch >= 25 else "N/A", "Footnote": "",
                         "Excess Readmission Ratio": err, "Predicted Readmission Rate": f"{rng.uniform(4, 22):.2f}",
                         "Expected Readmission Rate": f"{rng.uniform(4, 22):.2f}",
                         "Number of Readmissions": "Too Few to Report", "Start Date": "07/01/2021",
                         "End Date": "06/30/2024"})
    rows.append(rows[0])  # duplicate on purpose
    pd.DataFrame(rows).to_csv(raw / "hrrp.csv", index=False)
    gen = pd.DataFrame({
        "Facility ID": ids, "Facility Name": [f"Hospital {i}" for i in ids], "State": states,
        "Hospital Type": "Acute Care Hospitals", "Hospital Ownership": rng.choice(OWN, n, p=[.55, .25, .15, .05]),
        "Emergency Services": rng.choice(["Yes", "No"], n, p=[.93, .07]),
        "Hospital overall rating": rng.choice(["1", "2", "3", "4", "5", "Not Available"], n),
        "READM Group Measure Count": "11",
        "Count of READM Measures Better": rng.integers(0, 3, n).astype(str),
        "Count of READM Measures No Different": "8",
        "Count of READM Measures Worse": rng.choice(["0", "0", "1", "2", "Not Available"], n),
    })
    gen.to_csv(raw / "general_info.csv", index=False)


def test_pipeline_runs(tmp_path):
    raw, cl, rep = tmp_path / "raw", tmp_path / "clean", tmp_path / "reports"
    raw.mkdir()
    fake_cms(raw)
    hrrp, hosp = clean.run(raw, cl, rep)
    assert hrrp.duplicated(["facility_id", "condition_code"]).sum() == 0
    assert hrrp["facility_id"].str.len().eq(6).all()       # leading zeros restored
    assert hrrp["err"].notna().all()                        # suppressed rows dropped
    assert (rep / "cleaning_log.md").exists()
    assert len(hosp) > 300
    res = stats_tests.run(cl, rep)
    assert len(res["summary"]) >= 6
    assert res["summary"]["p_holm"].between(0, 1).all()
