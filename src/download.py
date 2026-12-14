"""Download the two CMS Hospital Compare files this project uses.

Why: pulling the data with a script (instead of clicking "Download" on the
website) makes the project reproducible. Anyone can rebuild the analysis from
scratch with one command, and we record exactly which file version was used.

Datasets (CMS Provider Data Catalog, https://data.cms.gov/provider-data/):
  * 9n3s-kdb3  Hospital Readmissions Reduction Program (HRRP), one row per
               hospital x condition, with the Excess Readmission Ratio (ERR).
  * xubh-q36u  Hospital General Information, one row per hospital, with type,
               ownership, emergency services, star rating and how many
               readmission measures are better/worse than the national rate.

The CMS metastore API tells us the current download URL for each dataset, so
the script keeps working when CMS publishes a new fiscal year's file.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

METASTORE = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{id}"
DATASETS = {
    "hrrp": "9n3s-kdb3",
    "general_info": "xubh-q36u",
}
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
HEADERS = {"User-Agent": "hospital-readmissions-analysis/1.0 (portfolio project)"}


def resolve_download_url(dataset_id: str) -> tuple[str, dict]:
    """Ask the CMS metastore for the dataset's current CSV download URL."""
    resp = requests.get(METASTORE.format(id=dataset_id), headers=HEADERS, timeout=60)
    resp.raise_for_status()
    meta = resp.json()
    for dist in meta.get("distribution", []):
        url = dist.get("downloadURL") or dist.get("data", {}).get("downloadURL")
        if url and url.lower().endswith(".csv"):
            return url, meta
    raise RuntimeError(f"No CSV distribution found for dataset {dataset_id}")


def download(name: str, dataset_id: str, force: bool = False) -> Path:
    out = RAW_DIR / f"{name}.csv"
    if out.exists() and not force:
        print(f"[skip] {out.name} already exists (use --force to re-download)")
        return out
    url, meta = resolve_download_url(dataset_id)
    print(f"[get ] {name}: {url}")
    with requests.get(url, headers=HEADERS, timeout=300, stream=True) as r:
        r.raise_for_status()
        with open(out, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
    # Keep a small provenance record next to the data.
    prov = {
        "dataset_id": dataset_id,
        "title": meta.get("title"),
        "modified": meta.get("modified"),
        "download_url": url,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (RAW_DIR / f"{name}.meta.json").write_text(json.dumps(prov, indent=2))
    print(f"[done] {out.name} ({out.stat().st_size / 1e6:.1f} MB)")
    return out


def main(force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name, dataset_id in DATASETS.items():
        download(name, dataset_id, force=force)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="re-download even if files exist")
    main(force=ap.parse_args().force)
