"""
pipeline/02_expand_corpus.py
============================
Phase 2: Controlled Expansion of Employment/Service-Law Corpus from AWS Open Data S3.

- Streams candidate PDFs in-memory (zero permanent local PDF storage).
- Deduplicates by file_id, SHA-256 hash, and normalized text hash.
- Applies domain relevance filtering and extraction quality checks.
- Preserves original data/manifest.csv and existing data/interim/corpus/*.json.
- Writes new provenance records to data/manifest_v2.csv and QA report to docs/corpus_expansion_qa.md.
"""

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Import shared cleaning & segmentation from existing pipeline
sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

_extract_clean = import_module("02_extract_clean")
clean_legal_text = _extract_clean.clean_legal_text
segment_paragraphs = _extract_clean.segment_paragraphs

BASE_S3_PDF_URL = "https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf"
BASE_S3_INDEX_URL = "https://indian-supreme-court-judgments.s3.amazonaws.com/data/tar"
RAW_INDEX_DIR = Path("data/raw/metadata")
CORPUS_DIR = Path("data/interim/corpus")
ORIG_MANIFEST_PATH = Path("data/manifest.csv")
MANIFEST_V2_PATH = Path("data/manifest_v2.csv")
QA_REPORT_PATH = Path("docs/corpus_expansion_qa.md")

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

# Refined domain keywords (excludes noisy standalone 'cat')
STRONG_EMPLOYMENT_KEYWORDS = [
    r"\bindustrial disputes act\b",
    r"\bworkman\b",
    r"\bworkmen\b",
    r"\bindustrial tribunal\b",
    r"\blabour court\b",
    r"\barticle 311\b",
    r"\bcentral administrative tribunal\b",
    r"\bdomestic enquir(?:y|ies)\b",
    r"\bdisciplinary proceedings\b",
    r"\bdepartmental inquir(?:y|ies)\b",
    r"\bwrongful dismissal\b",
    r"\btermination of service\b",
    r"\bcompulsory retirement\b",
    r"\bretrenchment\b",
    r"\breinstatement\b",
    r"\bback wages\b",
]

SUPPORTING_EMPLOYMENT_KEYWORDS = [
    r"\bstanding orders\b",
    r"\bmisconduct\b",
    r"\bseniority list\b",
    r"\bpromotion\b",
    r"\bsuspension\b",
    r"\bcharge[- ]sheet\b",
    r"\bshow[- ]cause notice\b",
    r"\bprinciples of natural justice\b",
    r"\baudi alteram partem\b",
    r"\bservice rules\b",
    r"\bpension\b",
    r"\bgratuity\b",
    r"\bsuperannuation\b",
    r"\bdismissal from service\b",
    r"\bremoval from service\b",
]


def create_session() -> requests.Session:
    s = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=0.8,
        status_forcelist=[429, 500, 502, 503, 504],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retries, pool_connections=12, pool_maxsize=12)
    s.mount("https://", adapter)
    s.headers.update({"User-Agent": "VidhiLens/1.0 (Academic Research; Corpus Expansion)"})
    return s


def load_or_fetch_index(session: requests.Session, year: int) -> list[str]:
    RAW_INDEX_DIR.mkdir(parents=True, exist_ok=True)
    index_file = RAW_INDEX_DIR / f"index_{year}.json"
    if not index_file.exists():
        url = f"{BASE_S3_INDEX_URL}/year={year}/english/english.index.json"
        resp = session.get(url, timeout=15)
        if resp.status_code != 200:
            print(f"[-] Could not fetch index for {year}: HTTP {resp.status_code}")
            return []
        with open(index_file, "w", encoding="utf-8") as f:
            f.write(resp.text)
    with open(index_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    files = []
    for part in data.get("parts", []):
        files.extend(part.get("files", []))
    return files


def extract_better_metadata(p1_text: str, file_id: str, year: int) -> dict:
    """Extracts title, appeal number, and bench from the first page."""
    lines = [line.strip() for line in p1_text.splitlines() if line.strip()]
    title = ""
    for i, line in enumerate(lines[:40]):
        m_inline = re.match(r"^(.+?)\s+(?:versus|vs\.?|v\.)\s+(.+)$", line, re.IGNORECASE)
        if m_inline and len(m_inline.group(1)) > 2 and len(m_inline.group(2)) > 2:
            title = f"{m_inline.group(1).strip()} v. {m_inline.group(2).strip()}"
            break
        if re.fullmatch(r"(?:versus|vs\.?|v\.)", line, re.IGNORECASE):
            before = lines[i - 1] if i > 0 else ""
            after = lines[i + 1] if i + 1 < len(lines) else ""
            if before and after:
                title = f"{before} v. {after}".strip()
                break

    appeal_match = re.search(
        r"\((?:Civil|Criminal|Special Leave|Writ)\s+(?:Appeal|Petition)[^)]*\)",
        p1_text,
        re.IGNORECASE,
    )
    appeal_no = appeal_match.group(0).strip() if appeal_match else ""

    bench_match = re.search(r"\[([^\]]+,\s*(?:JJ?\.|CJI|Judges?))\]", p1_text)
    bench = bench_match.group(1).strip() if bench_match else ""

    return {
        "file_id": file_id,
        "year": year,
        "title": (title[:240] if title else file_id),
        "appeal_no": appeal_no,
        "bench": bench,
    }


def check_employment_domain(text: str) -> tuple[bool, list[str]]:
    """Checks domain relevance with stricter guardrails against false positives."""
    lower = text.lower()
    strong_hits = []
    support_hits = []

    for kw in STRONG_EMPLOYMENT_KEYWORDS:
        if re.search(kw, lower):
            strong_hits.append(kw.replace(r"\b", "").replace(r"\?", "?"))
    for kw in SUPPORTING_EMPLOYMENT_KEYWORDS:
        if re.search(kw, lower):
            support_hits.append(kw.replace(r"\b", "").replace(r"\?", "?"))

    all_hits = strong_hits + support_hits
    # Require either >=1 strong hit AND >=2 total hits, OR >=3 total hits
    is_match = (len(strong_hits) >= 1 and len(all_hits) >= 2) or (len(all_hits) >= 3)
    return is_match, all_hits


def process_candidate(session: requests.Session, year: int, filename: str) -> dict:
    file_id = f"{year}/{filename}"
    url = f"{BASE_S3_PDF_URL}/year={year}/english/{filename}"
    try:
        resp = session.get(url, timeout=20)
        if resp.status_code != 200:
            return {"file_id": file_id, "year": year, "status": "rejected", "reason": f"http_{resp.status_code}"}

        pdf_bytes = resp.content
        size_bytes = len(pdf_bytes)
        sha256 = hashlib.sha256(pdf_bytes).hexdigest()

        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        n_pages = len(doc)
        if n_pages == 0:
            return {"file_id": file_id, "year": year, "status": "rejected", "reason": "empty_pdf"}

        pages_text = [doc[p].get_text("text") for p in range(n_pages)]
        raw_text = "\n\n".join(pages_text)

        if len(raw_text.strip()) < 500:
            return {"file_id": file_id, "year": year, "status": "rejected", "reason": "too_short_or_scanned"}

        is_rel, matched_kws = check_employment_domain(raw_text)
        if not is_rel:
            return {"file_id": file_id, "year": year, "status": "rejected", "reason": "non_domain"}

        cleaned = clean_legal_text(raw_text)
        paragraphs = segment_paragraphs(cleaned)
        if len(paragraphs) < 4:
            return {"file_id": file_id, "year": year, "status": "rejected", "reason": "too_few_paragraphs"}

        norm_text_hash = hashlib.sha256(re.sub(r"\s+", " ", cleaned.lower()).encode("utf-8")).hexdigest()
        metadata = extract_better_metadata(pages_text[0], file_id, year)

        return {
            "status": "accepted",
            "file_id": file_id,
            "year": year,
            "source_url": url,
            "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sha256": sha256,
            "size_bytes": size_bytes,
            "norm_text_hash": norm_text_hash,
            "corpus_doc": {
                "file_id": file_id,
                "year": year,
                "metadata": metadata,
                "n_pages": n_pages,
                "n_paragraphs": len(paragraphs),
                "matched_keywords": matched_kws,
                "paragraphs": paragraphs,
                "status": "extracted_domain_match",
            },
        }
    except Exception as exc:
        return {"file_id": file_id, "year": year, "status": "rejected", "reason": f"error:{type(exc).__name__}"}


def run_expansion(years: list[int], target_per_year: int = 10, max_scan_per_year: int = 120):
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    session = create_session()

    # Load existing corpus and manifest for deduplication
    seen_file_ids: set[str] = set()
    seen_sha256: dict[str, str] = {}
    seen_text_hashes: dict[str, str] = {}

    if ORIG_MANIFEST_PATH.exists():
        with open(ORIG_MANIFEST_PATH, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                seen_file_ids.add(row["file_id"])
                if row.get("sha256"):
                    seen_sha256[row["sha256"]] = row["file_id"]

    existing_corpus_files = list(CORPUS_DIR.glob("*.json"))
    for cf in existing_corpus_files:
        with open(cf, "r", encoding="utf-8") as f:
            d = json.load(f)
        seen_file_ids.add(d["file_id"])
        txt = " ".join(p.get("text", "") for p in d.get("paragraphs", []))
        th = hashlib.sha256(re.sub(r"\s+", " ", txt.lower()).encode("utf-8")).hexdigest()
        seen_text_hashes[th] = d["file_id"]

    print(f"[*] Existing corpus: {len(existing_corpus_files)} judgments | Manifest IDs tracked: {len(seen_file_ids)}")

    stats = Counter()
    rejection_reasons = Counter()
    new_manifest_rows = []
    year_counts = Counter()
    topic_counts = Counter()
    total_streamed_bytes = 0

    for year in years:
        files = load_or_fetch_index(session, year)
        if not files:
            continue

        # Filter out already-seen file_ids before scanning
        candidates = [fn for fn in files if f"{year}/{fn}" not in seen_file_ids][:max_scan_per_year]
        print(f"\n[*] Year {year}: scanning up to {len(candidates)} candidates (target={target_per_year} matches)...")

        accepted_this_year = 0
        # Process in small batches with ThreadPoolExecutor
        batch_size = 12
        for start in range(0, len(candidates), batch_size):
            if accepted_this_year >= target_per_year:
                break
            batch = candidates[start : start + batch_size]
            with ThreadPoolExecutor(max_workers=6) as pool:
                futures = {pool.submit(process_candidate, session, year, fn): fn for fn in batch}
                for fut in as_completed(futures):
                    res = fut.result()
                    stats["examined"] += 1

                    if res["status"] != "accepted":
                        stats["rejected"] += 1
                        rejection_reasons[res["reason"]] += 1
                        continue

                    if accepted_this_year >= target_per_year:
                        continue

                    sha = res["sha256"]
                    th = res["norm_text_hash"]
                    fid = res["file_id"]
                    total_streamed_bytes += res["size_bytes"]

                    if sha in seen_sha256:
                        stats["duplicates_removed"] += 1
                        rejection_reasons["duplicate_sha256"] += 1
                        continue
                    if th in seen_text_hashes:
                        stats["duplicates_removed"] += 1
                        rejection_reasons["duplicate_text"] += 1
                        continue

                    seen_sha256[sha] = fid
                    seen_text_hashes[th] = fid
                    seen_file_ids.add(fid)

                    doc = res["corpus_doc"]
                    out_file = CORPUS_DIR / f"{year}_{Path(fid).name}.json"
                    with open(out_file, "w", encoding="utf-8") as f:
                        json.dump(doc, f, indent=2)

                    new_manifest_rows.append({
                        "file_id": fid,
                        "year": str(year),
                        "source_url": res["source_url"],
                        "retrieved_at": res["retrieved_at"],
                        "sha256": sha,
                        "size_bytes": res["size_bytes"],
                        "licence": LICENCE,
                        "attribution": ATTRIBUTION,
                        "status": "verified",
                        "is_duplicate": "no",
                        "duplicate_of": "",
                    })

                    accepted_this_year += 1
                    stats["accepted"] += 1
                    year_counts[year] += 1
                    for kw in doc["matched_keywords"]:
                        topic_counts[kw] += 1

                    print(
                        f"  [+] ({accepted_this_year}/{target_per_year}) {fid} | "
                        f"{doc['n_pages']}p, {doc['n_paragraphs']} paras | "
                        f"{doc['metadata']['title'][:50]}"
                    )

        time.sleep(0.1)

    # Write manifest_v2.csv (new entries)
    MANIFEST_V2_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_V2_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(new_manifest_rows)

    # Compute total corpus stats
    all_corpus_files = list(CORPUS_DIR.glob("*.json"))
    all_years = Counter()
    for cf in all_corpus_files:
        with open(cf, "r", encoding="utf-8") as f:
            all_years[json.load(f)["year"]] += 1

    corpus_json_mb = sum(f.stat().st_size for f in all_corpus_files) / (1024 * 1024)

    # Write QA report
    QA_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(QA_REPORT_PATH, "w", encoding="utf-8") as rf:
        rf.write("# VidhiLens — Phase 2: Corpus Expansion & Quality Assurance Report\n\n")
        rf.write(f"**Run Timestamp:** {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n\n")
        rf.write("## 1. Acquisition & Filtering Summary\n\n")
        rf.write("| Metric | Count |\n|---|---:|\n")
        rf.write(f"| Total Candidate Judgments Examined | {stats['examined']} |\n")
        rf.write(f"| New Relevant Judgments Selected & Extracted | {stats['accepted']} |\n")
        rf.write(f"| Total Rejected | {stats['rejected']} |\n")
        rf.write(f"| Total Duplicates Removed (SHA-256 / Text) | {stats['duplicates_removed']} |\n")
        rf.write(f"| Prior Unique Judgments | {len(existing_corpus_files)} |\n")
        rf.write(f"| **Final Unique Judgments in Corpus** | **{len(all_corpus_files)}** |\n")
        rf.write(f"| Local PDF Files Stored | 0 (streamed in-memory only) |\n")
        rf.write(f"| Corpus JSON Disk Footprint (`data/interim/corpus/`) | {corpus_json_mb:.2f} MB |\n\n")

        rf.write("## 2. Rejection Reasons\n\n")
        rf.write("| Reason | Count |\n|---|---:|\n")
        for reason, cnt in rejection_reasons.most_common():
            rf.write(f"| `{reason}` | {cnt} |\n")

        rf.write("\n## 3. Year Distribution (Full Expanded Corpus)\n\n")
        rf.write("| Year | Judgments |\n|---:|---:|\n")
        for y in sorted(all_years.keys()):
            rf.write(f"| {y} | {all_years[y]} |\n")

        rf.write("\n## 4. Top Matched Legal Subtopics (New Judgments)\n\n")
        rf.write("| Keyword / Subtopic | Matches |\n|---|---:|\n")
        for kw, cnt in topic_counts.most_common(15):
            rf.write(f"| {kw} | {cnt} |\n")

    print("\n" + "=" * 70)
    print(f"PHASE 2 COMPLETE: Added {stats['accepted']} new judgments (Total: {len(all_corpus_files)})")
    print(f"Manifest v2: {MANIFEST_V2_PATH}")
    print(f"QA Report  : {QA_REPORT_PATH}")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Expand employment/service-law corpus")
    parser.add_argument("--years", nargs="+", type=int, default=[2018, 2019, 2020, 2021, 2022, 2023, 2024])
    parser.add_argument("--target-per-year", type=int, default=9)
    parser.add_argument("--max-scan-per-year", type=int, default=150)
    args = parser.parse_args()
    run_expansion(args.years, args.target_per_year, args.max_scan_per_year)


if __name__ == "__main__":
    main()
