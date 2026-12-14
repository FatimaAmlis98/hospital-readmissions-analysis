"""Reproduce the whole project with one command:

    python run_all.py              # download data, clean, chart, test, write reports, run notebooks
    python run_all.py --skip-download   # reuse files already in data/raw/
    python run_all.py --no-notebooks    # skip executing the notebooks (faster)
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from src import clean, download, eda, report, stats_tests  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--force-download", action="store_true")
    ap.add_argument("--no-notebooks", action="store_true")
    ap.add_argument("--no-png", action="store_true", help="save charts as HTML only")
    args = ap.parse_args()

    print("\n== 1/5 Download ==")
    if not args.skip_download:
        download.main(force=args.force_download)

    print("\n== 2/5 Clean ==")
    hrrp, _ = clean.run()

    print("\n== 3/5 Charts ==")
    h, H = eda.load()
    eda.save_all(eda.all_figures(h, H), png=not args.no_png)

    print("\n== 4/5 Statistical tests ==")
    res = stats_tests.run()
    report.run(res, h)

    if not args.no_notebooks:
        print("\n== 5/5 Execute notebooks ==")
        for nb in sorted((ROOT / "notebooks").glob("*.ipynb")):
            print(f"  running {nb.name}")
            subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook",
                            "--execute", "--inplace", str(nb)], check=True)
    print("\nDone. See reports/stats_summary.md and reports/auto_summary.md")


if __name__ == "__main__":
    main()
