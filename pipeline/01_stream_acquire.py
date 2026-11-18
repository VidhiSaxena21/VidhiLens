"""
pipeline/01_stream_acquire.py
=============================
Stage 1: Phase 1.6 & 1.7 - Stream-and-Ephemeral Acquisition & Provenance Pipeline
Streams candidate PDFs from AWS Open Data S3 in memory using requests with retries,
computes SHA-256 for provenance without permanent storage overhead,
and generates the verifiable data/manifest.csv.
"""

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_S3_PDF_URL = "https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf"
INDEX_DIR = Path("data/raw/metadata")
MANIFEST_PATH = Path("data/manifest.csv")
LICENCE = "CC-BY-4.0"
ATTRIBUTION = (
    "Indian Supreme Court Judgments dataset by Dattam Labs / vanga, "
    "AWS Open Data, CC-BY-4.0. Original source: eCourts platform."
)

FIELDNAMES = [
    "file_id",
    "year",
    "source_url",
    "retrieved_at",
    "sha256",
    "size_bytes",
    "licence",
    "attribution",
    "status",
    "is_duplicate",
    "duplicate_of",
]


def create_resilient_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        raise_on_status=False
    )
    adapter = HTTPAdapter(max_retries=retries, pool_connections=10, pool_maxsize=10)
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "VidhiLens/1.0 (Academic Research; Legal Discovery)"})
    return session


def load_index(year: int) -> list[str]:
    index_file = INDEX_DIR / f"index_{year}.json"
    if not index_file.exists():
        print(f"[-] Index file {index_file} not found.")
        return []
    with open(index_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    files = []
    for part in data.get("parts", []):
        files.extend(part.get("files", []))
    return files


def load_existing_manifest() -> dict[str, dict]:
    if not MANIFEST_PATH.exists():
        return {}
    existing = {}
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            existing[row["file_id"]] = row
    return existing


def stream_pdf_and_hash(session: requests.Session, year: int, filename: str) -> tuple[str, int, str]:
    url = f"{BASE_S3_PDF_URL}/year={year}/english/{filename}"
    h = hashlib.sha256()
    size = 0
    try:
        resp = session.get(url, stream=True, timeout=12)
        if resp.status_code != 200:
            return "", 0, f"HTTP {resp.status_code}"
        for chunk in resp.iter_content(chunk_size=65536):
            if chunk:
                h.update(chunk)
                size += len(chunk)
        return h.hexdigest(), size, ""
    except Exception as exc:
        return "", 0, str(exc)


def run_pipeline(years: list[int], sample_per_year: int = 4):
    print("\n" + "=" * 70)
    print("STAGE 1: HYBRID STREAM ACQUISITION & PROVENANCE PIPELINE")
    print("=" * 70)

    session = create_resilient_session()
    existing_manifest = load_existing_manifest()
    seen_hashes: dict[str, str] = {
        row["sha256"]: row["file_id"]
        for row in existing_manifest.values()
        if row.get("sha256") and row.get("is_duplicate") == "no"
    }

    manifest_rows = list(existing_manifest.values())
    processed_count = 0
    streamed_bytes = 0

    for year in years:
        pdf_list = load_index(year)
        if not pdf_list:
            continue

        target_files = pdf_list[:sample_per_year]
        print(f"\n[*] Year {year}: Verifying {len(target_files)} judgments...")

        for idx, filename in enumerate(target_files, 1):
            file_id = f"{year}/{filename}"
            if file_id in existing_manifest and existing_manifest[file_id].get("status") == "verified":
                print(f"  [{idx}/{len(target_files)}] [CACHED] {file_id}")
                continue

            print(f"  [{idx}/{len(target_files)}] [STREAM] {file_id} ...", end=" ", flush=True)
            sha, size, err = stream_pdf_and_hash(session, year, filename)

            if err:
                print(f"FAILED ({err})")
                manifest_rows.append({
                    "file_id": file_id,
                    "year": str(year),
                    "source_url": f"{BASE_S3_PDF_URL}/year={year}/english/{filename}",
                    "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "sha256": "",
                    "size_bytes": 0,
                    "licence": LICENCE,
                    "attribution": ATTRIBUTION,
                    "status": f"failed: {err}",
                    "is_duplicate": "no",
                    "duplicate_of": "",
                })
                continue

            is_dup = sha in seen_hashes
            dup_of = seen_hashes[sha] if is_dup else ""
            if not is_dup:
                seen_hashes[sha] = file_id

            status_str = "DUPLICATE" if is_dup else "OK"
            print(f"{status_str} | SHA: {sha[:12]}... | {size / 1024:.1f} KB")

            manifest_rows.append({
                "file_id": file_id,
                "year": str(year),
                "source_url": f"{BASE_S3_PDF_URL}/year={year}/english/{filename}",
                "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "sha256": sha,
                "size_bytes": size,
                "licence": LICENCE,
                "attribution": ATTRIBUTION,
                "status": "verified",
                "is_duplicate": "yes" if is_dup else "no",
                "duplicate_of": dup_of,
            })

            processed_count += 1
            streamed_bytes += size
            time.sleep(0.1)

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(manifest_rows)

    print("\n" + "=" * 70)
    print("PROVENANCE MANIFEST SUMMARY")
    print("=" * 70)
    print(f"Manifest File        : {MANIFEST_PATH}")
    print(f"Total Entries Tracked: {len(manifest_rows)}")
    print(f"Verified Records     : {sum(1 for r in manifest_rows if r['status'] == 'verified')}")
    print(f"Total Streamed Volume: {streamed_bytes / (1024 * 1024):.2f} MB")
    print(f"Local PDF Disk Used  : 0.00 MB (Preserved zero local footprint)")
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Stream judgment PDFs with resilient requests")
    parser.add_argument("--years", nargs="+", type=int, default=[2018, 2020, 2022, 2024])
    parser.add_argument("--sample-per-year", type=int, default=3)
    args = parser.parse_args()

    run_pipeline(args.years, args.sample_per_year)


if __name__ == "__main__":
    main()
