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

import shutil

import requests

METASTORE = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{id}"
DATASETS = {
    "hrrp": "9n3s-kdb3",
    "general_info": "xubh-q36u",
}
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
# CMS's firewall (Akamai) accepts or rejects requests by User-Agent, and which
# one it accepts differs between networks: from some it returns 403 to browser
# headers, from others to the python-requests default. So each request tries
# these header sets in turn and keeps the first one that is not refused.
BROWSER = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/csv,application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://data.cms.gov/provider-data/",
}
HEADER_SETS = [{}, {"User-Agent": "curl/8.5.0", "Accept": "*/*"}, BROWSER]
# Known-good direct links (checked December 2026), used if the metadata API fails.
FALLBACK_URLS = {
    "hrrp": "https://data.cms.gov/provider-data/sites/default/files/resources/"
            "a171bc36c488d3e0dc33ec63abb469a6_1770163617/"
            "FY_2026_Hospital_Readmissions_Reduction_Program_Hospital.csv",
    "general_info": "https://data.cms.gov/provider-data/sites/default/files/resources/"
                    "d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv",
}
# File-name patterns of the CSVs as they arrive from the website's Download button,
# so a manually downloaded file in your Downloads folder is picked up too.
MANUAL_PATTERNS = {
    "hrrp": "*Hospital_Readmissions_Reduction_Program_Hospital*.csv",
    "general_info": "Hospital_General_Information*.csv",
}
LANDING_PAGES = {
    "hrrp": "https://data.cms.gov/provider-data/dataset/9n3s-kdb3",
    "general_info": "https://data.cms.gov/provider-data/dataset/xubh-q36u",
}


def get(url: str, **kwargs) -> requests.Response:
    """GET with each header set in turn; return the first response that is not a 403."""
    for headers in HEADER_SETS:
        resp = requests.get(url, headers=headers, **kwargs)
        if resp.status_code != 403:
            break
        resp.close()
    resp.raise_for_status()
    return resp


def resolve_download_url(dataset_id: str) -> tuple[str, dict]:
    """Ask the CMS metastore for the dataset's current CSV download URL."""
    resp = get(METASTORE.format(id=dataset_id), timeout=60)
    meta = resp.json()
    for dist in meta.get("distribution", []):
        url = dist.get("downloadURL") or dist.get("data", {}).get("downloadURL")
        if url and url.lower().endswith(".csv"):
            return url, meta
    raise RuntimeError(f"No CSV distribution found for dataset {dataset_id}")


def fetch(url: str, out: Path) -> None:
    with get(url, timeout=300, stream=True) as r:
        with open(out, "wb") as fh:
            for chunk in r.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
    head = out.read_bytes()[:200].lower()
    if b"<html" in head or b"<!doctype" in head:
        out.unlink()
        raise RuntimeError("server returned a web page instead of a CSV")


def from_downloads_folder(name: str, out: Path) -> bool:
    """Use a CSV you downloaded yourself from the CMS website, if there is one."""
    folder = Path.home() / "Downloads"
    hits = sorted(folder.glob(MANUAL_PATTERNS[name]), key=lambda p: p.stat().st_mtime, reverse=True)
    if hits:
        shutil.copy(hits[0], out)
        print(f"[copy] {name}: using {hits[0]}")
        return True
    return False


def download(name: str, dataset_id: str, force: bool = False) -> Path:
    out = RAW_DIR / f"{name}.csv"
    if out.exists() and not force:
        print(f"[skip] {out.name} already exists (use --force to re-download)")
        return out
    meta: dict = {}
    try:  # 1. current file via the CMS metadata API
        url, meta = resolve_download_url(dataset_id)
        print(f"[get ] {name}: {url}")
        fetch(url, out)
    except Exception as exc:
        print(f"[warn] metadata API route failed ({exc}); trying direct link")
        url = FALLBACK_URLS[name]
        try:  # 2. known direct link
            fetch(url, out)
        except Exception as exc2:
            print(f"[warn] direct link failed ({exc2}); looking in your Downloads folder")
            url = "manual download"
            if not from_downloads_folder(name, out):  # 3. a file you downloaded yourself
                raise SystemExit(
                    f"\nCould not download the {name} file automatically.\n"
                    f"Open {LANDING_PAGES[name]} in your browser, click Download, and save the CSV to\n"
                    f"your Downloads folder (or copy it to {out}). Then run the pipeline again.")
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
