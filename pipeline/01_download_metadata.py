"""
pipeline/01_download_metadata.py
================================
Stage 1: Phase 1.4 & 1.5 - Cloud-Based Index & Metadata Fetcher
Downloads only the lightweight JSON indices for target years from
the AWS Open Data S3 bucket (s3://indian-supreme-court-judgments/).

Usage:
------
    python pipeline/01_download_metadata.py --years 2018 2020 2022 2024
"""

import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_S3_URL = "https://indian-supreme-court-judgments.s3.amazonaws.com"
META_DIR = Path("data/raw/metadata")


def ensure_dirs():
    META_DIR.mkdir(parents=True, exist_ok=True)


def fetch_year_index(year: int) -> dict:
    url = f"{BASE_S3_URL}/data/tar/year={year}/english/english.index.json"
    dest = META_DIR / f"index_{year}.json"
    print(f"[*] Fetching index for {year} from {url}...")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "VidhiLens/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
            obj = json.loads(data.decode("utf-8"))
            with open(dest, "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2)
            print(f"    [+] Saved {dest} ({len(data)} bytes, {obj.get('file_count', 0)} files)")
            return obj
    except Exception as exc:
        print(f"    [-] Failed to fetch index for {year}: {exc}")
        return {}


def summarize_indices(years: list[int]):
    print("\n" + "=" * 60)
    print("STAGE 1 — METADATA & CORPUS AUDIT SUMMARY")
    print("=" * 60)
    total_files = 0
    total_size_bytes = 0

    for year in years:
        dest = META_DIR / f"index_{year}.json"
        if not dest.exists():
            continue
        with open(dest, "r", encoding="utf-8") as f:
            obj = json.load(f)
        count = obj.get("file_count", 0)
        size_human = obj.get("total_size_human", "N/A")
        size_bytes = obj.get("total_size", 0)
        total_files += count
        total_size_bytes += size_bytes
        print(f"Year {year:4d}: {count:5d} English PDFs | Cloud Size: {size_human}")

    print("-" * 60)
    print(f"Total Cloud Pool : {total_files} judgments (~{total_size_bytes / (1024**3):.2f} GB in AWS S3)")
    print(f"Local Storage Used: < 1 MB (Index metadata files only)")
    print("=" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Fetch dataset indexes from AWS Open Data")
    parser.add_argument("--years", nargs="+", type=int, default=[2018, 2020, 2022, 2024], help="Years to inspect")
    args = parser.parse_args()

    ensure_dirs()
    print(f"[VidhiLens] Initiating Stage 1 metadata acquisition for years: {args.years}")
    for y in args.years:
        fetch_year_index(y)
    summarize_indices(args.years)


if __name__ == "__main__":
    main()
