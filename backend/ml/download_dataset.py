"""Download the Kaggle dataset archive when public access is available.

If Kaggle requires an account in your environment, download the CSV manually
from the dataset page and place it in backend/data/raw/. The training script
accepts any local CSV path.
"""

from __future__ import annotations

import argparse
import urllib.request
import zipfile
from pathlib import Path

DATASET_URL = "https://www.kaggle.com/api/v1/datasets/download/tobiasbueck/multilingual-customer-support-tickets"
DEFAULT_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    archive = args.output_dir / "multilingual-customer-support-tickets.zip"
    print(f"Downloading {DATASET_URL}")
    request = urllib.request.Request(DATASET_URL, headers={"User-Agent": "wasl-ops-portfolio/0.1"})
    with urllib.request.urlopen(request, timeout=120) as response, archive.open("wb") as handle:
        handle.write(response.read())
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(args.output_dir)
    print("CSV files:")
    for path in sorted(args.output_dir.glob("*.csv")):
        print(f"- {path} ({path.stat().st_size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()
