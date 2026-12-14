# Cleaning log

Generated automatically by `src/clean.py`. Each rule lists the row count before and after it ran, and why it exists.

## Source files

- `hrrp.csv`: {   "dataset_id": "9n3s-kdb3",   "title": "Hospital Readmissions Reduction Program",   "modified": "2026-01-26",   "download_url": "https://data.cms.gov/provider-data/sites/default/files/resources/a171bc36c488d3e0dc33ec63abb469a6_1770163617/FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv",   "downloaded_at_utc": "2026-12-14T07:00:35+00:00",   "note": "downloaded manually from the CMS website" }
- `general_info.csv`: {   "dataset_id": "xubh-q36u",   "title": "Hospital General Information",   "modified": "2026-10-26",   "download_url": "https://data.cms.gov/provider-data/sites/default/files/resources/d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv",   "downloaded_at_utc": "2026-12-14T07:00:37+00:00",   "note": "downloaded manually from the CMS website" }

## Rules applied

| # | Table | Rule | Rows before | Rows after | Change | Why | Detail |
|---|---|---|---:|---:|---:|---|---|
| 1 | hrrp | Load raw file, snake_case column names | 18,330 | 18,330 | +0 | Consistent names make code readable and robust to CMS renames. |  |
| 2 | hrrp | Convert 'N/A' / 'Too Few to Report' / 'Not Available' to missing | 18,330 | 18,330 | +0 | Suppressed or unavailable values are not zeros. | 'N/A': 36,528 cells, 'Too Few to Report': 3,683 cells |
| 3 | hrrp | Standardize facility ID to 6-char text | 18,330 | 18,330 | +0 | Keeps leading zeros so the join to hospital info works. |  |
| 4 | hrrp | Map measure code to condition name | 18,330 | 18,330 | +0 | Readable labels for charts. | 0 rows with unrecognized code |
| 5 | hrrp | Convert discharges, ERR, predicted/expected rates, readmissions to numbers | 18,330 | 18,330 | +0 | They arrive as text; analysis needs numeric types. | ERR missing in 6,610 rows |
| 6 | hrrp | Parse performance-period start/end dates | 18,330 | 18,330 | +0 | Documents which discharge period the ratios describe. | 2021-07-01 to 2024-06-30 |
| 7 | hrrp | Drop rows with no Excess Readmission Ratio or unknown condition | 18,330 | 11,720 | -6,610 | ERR is the outcome; CMS suppresses it for low-volume hospitals. Imputing it would invent results. |  |
| 8 | hrrp | Drop duplicate hospital x condition rows | 11,720 | 11,720 | +0 | Each hospital should appear once per condition. |  |
| 9 | hrrp | Drop impossible ERR values (<= 0 or >= 5) | 11,720 | 11,720 | +0 | ERR is a ratio centered on 1; values outside (0, 5) are data errors. |  |
| 10 | hrrp | Flag ERR outliers within each condition (IQR 1.5x and |z| > 3) | 11,720 | 11,720 | +0 | Flagged, not removed: extreme hospitals are real and matter for targeting. | IQR flags: 250; z flags: 84 |
| 11 | general_info | Load raw file, snake_case column names | 5,435 | 5,435 | +0 | Consistent names. |  |
| 12 | general_info | Convert 'Not Available' etc. to missing | 5,435 | 5,435 | +0 | Suppressed values are not zeros. | 'Not Available': 28,167 cells |
| 13 | general_info | Standardize facility ID, drop duplicate IDs | 5,435 | 5,435 | +0 | One row per hospital. |  |
| 14 | general_info | Keep hospital traits; group 12 ownership labels into 6 groups; convert rating and readmission-measure counts to numbers | 5,435 | 5,435 | +0 | Small ownership categories cannot be tested on their own. | Non-profit: 2,952; Government: 1,158; For-profit: 1,064; Federal / Tribal: 181; Physician-owned: 80 |
| 15 | hospitals | Aggregate HRRP to one row per hospital (discharge-weighted mean ERR) | 11,720 | 2,833 | -8,887 | Hospital traits are hospital-level, so the outcome must be too. Weighting by discharges stops a 30-case condition from counting as much as a 900-case one. |  |
| 16 | hospitals | Inner join to Hospital General Information on facility ID | 2,833 | 2,804 | -29 | Adds ownership, type, rating. | 29 HRRP hospitals had no match |
| 17 | hospitals | Add size band (discharge-volume quartile) and 'worse than national' flags | 2,804 | 2,804 | +0 | Size is a volume proxy (no bed count in file). Worse-than-national uses CMS's count of readmission measures worse than national. | worse than national: 1,776 hospitals; 343 hospitals have every discharge count suppressed by CMS, so no size band |
