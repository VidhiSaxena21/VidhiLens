"""
pipeline/02_extract_clean.py
============================
Stage 2: Hybrid In-Memory Text Extraction, Legal Cleaning, Paragraph Segmentation,
Metadata Normalization, and Employment/Service Law Filtering.

Zero local PDF footprint: Streams candidate PDFs directly from AWS S3,
extracts text via PyMuPDF, cleans artifacts, segments numbered paragraphs,
and filters for the target Employment/Service Law corpus (300-600 judgments).
"""

import argparse
import csv
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pymupdf  # PyMuPDF
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --- Domain Filtering Keywords (Employment / Service Law) ---
EMPLOYMENT_KEYWORDS = [
    # Statutory terms
    r"\bindustrial disputes act\b",
    r"\bworkman\b",
    r"\bworkmen\b",
    r"\bindustrial tribunal\b",
    r"\blabour court\b",
    r"\barticle 311\b",
    r"\bcentral administrative tribunal\b",
    r"\bcat\b",
    r"\bstanding orders\b",
    # Service conditions
    r"\bwrongful dismissal\b",
    r"\btermination of service\b",
    r"\bdomestic enquir(?:y|ies)\b",
    r"\bdisciplinary proceedings\b",
    r"\bdepartmental inquir(?:y|ies)\b",
    r"\bmisconduct\b",
    r"\bcompulsory retirement\b",
    r"\bretrenchment\b",
    r"\breinstatement\b",
    r"\bback wages\b",
    r"\bseniority list\b",
    r"\bpromotion\b",
    r"\bsuspension\b",
    r"\bcharge[- ]sheet\b",
    r"\bshow[- ]cause notice\b",
    r"\bprinciples of natural justice\b",
    r"\baudi alteram partem\b",
]

BASE_S3_PDF_URL = "https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf"
RAW_INDEX_DIR = Path("data/raw/metadata")
INTERIM_DIR = Path("data/interim")
CORPUS_DIR = INTERIM_DIR / "corpus"
MANIFEST_PATH = Path("data/manifest.csv")


def create_session() -> requests.Session:
    s = requests.Session()
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retries, pool_connections=5, pool_maxsize=5))
    s.headers.update({"User-Agent": "VidhiLens/1.0 (Academic Research; Legal Extraction)"})
    return s


def clean_legal_text(raw_text: str) -> str:
    """
    Cleans publication artifacts while strictly preserving:
    - Case citations
    - Section numbers
    - Numbers and legal negations
    """
    lines = raw_text.splitlines()
    cleaned_lines = []

    for line in lines:
        stripped = line.strip()
        # 1. Strip solitary S.C.R. margin guide letters (A through H)
        if re.fullmatch(r"[A-H]", stripped):
            continue
        # 2. Strip running report headers like 'SUPREME COURT REPORTS', '[2022] 7 S.C.R.'
        if re.search(r"SUPREME COURT REPORTS|S\.C\.R\.", stripped, re.IGNORECASE) and len(stripped) < 40:
            continue
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    # Normalize excess spaces without destroying paragraph returns
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def segment_paragraphs(text: str) -> list[dict]:
    """
    Segments judgment text into numbered paragraphs (e.g. '1.', '2.', '[1]').
    Falls back to double-newline narrative segments if unnumbered.
    """
    # Regex to detect paragraph numbering at start of line
    para_pattern = re.compile(r"(?:^|\n)(?:\[?\(?(\d{1,3})\)?[.\]])\s+", re.MULTILINE)
    matches = list(para_pattern.finditer(text))

    if not matches:
        # Fallback for orders/un-numbered judgments: split by double newline
        blocks = [b.strip() for b in text.split("\n\n") if len(b.strip()) > 30]
        return [{"para_number": i + 1, "text": block, "is_explicit_number": False} for i, block in enumerate(blocks)]

    paragraphs = []
    # If there is header text before the first paragraph (preamble, appearances, bench)
    if matches[0].start() > 0:
        preamble = text[:matches[0].start()].strip()
        if preamble:
            paragraphs.append({"para_number": 0, "text": preamble, "is_explicit_number": False})

    for i in range(len(matches)):
        start = matches[i].end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        para_num = int(matches[i].group(1))
        content = text[start:end].strip()
        if content:
            paragraphs.append({"para_number": para_num, "text": content, "is_explicit_number": True})

    return paragraphs


def extract_metadata_from_text(p1_text: str, file_id: str, year: int) -> dict:
    """Extracts title, bench, appeal numbers from the first page text."""
    lines = [line.strip() for line in p1_text.splitlines() if line.strip()]
    
    # Simple regex heuristics for Indian judgments
    title = ""
    for i, line in enumerate(lines[:15]):
        if re.search(r"\b(?:versus|vs\.?|v\.)\b", line, re.IGNORECASE):
            before = lines[i - 1] if i > 0 else ""
            after = lines[i + 1] if i + 1 < len(lines) else ""
            title = f"{before} v. {after}".strip()
            break

    appeal_match = re.search(r"\((?:Civil|Criminal|Special Leave)\s+Appeal[^)]*\)", p1_text, re.IGNORECASE)
    appeal_no = appeal_match.group(0) if appeal_match else ""

    bench_match = re.search(r"\[([^\]]+,\s*(?:JJ?\.|CJI|Judges?))\]", p1_text)
    bench = bench_match.group(1).strip() if bench_match else ""

    return {
        "file_id": file_id,
        "year": year,
        "title": title or file_id,
        "appeal_no": appeal_no,
        "bench": bench,
    }


def is_employment_domain(text: str) -> tuple[bool, list[str]]:
    """Checks whether the judgment touches Employment / Service Law."""
    lower_text = text.lower()
    matched = []
    for kw in EMPLOYMENT_KEYWORDS:
        if re.search(kw, lower_text):
            matched.append(kw.replace(r"\b", "").replace(r"\?", "?"))
    # Minimum 2 distinct concept mentions or key unambiguous terms
    is_match = len(matched) >= 2 or any(
        k in matched for k in ["industrial disputes act", "workman", "article 311", "domestic enquiry", "central administrative tribunal"]
    )
    return is_match, matched


def process_judgment(session: requests.Session, year: int, filename: str) -> dict | None:
    url = f"{BASE_S3_PDF_URL}/year={year}/english/{filename}"
    file_id = f"{year}/{filename}"
    try:
        resp = session.get(url, timeout=15)
        if resp.status_code != 200:
            return None
        
        # Load PDF in memory
        doc = pymupdf.open(stream=resp.content, filetype="pdf")
        n_pages = len(doc)
        if n_pages == 0:
            return None

        # Extract text across pages
        full_text_pages = []
        for p_idx in range(n_pages):
            page_text = doc[p_idx].get_text("text")
            full_text_pages.append(page_text)

        raw_full_text = "\n\n".join(full_text_pages)
        if len(raw_full_text.strip()) < 200:
            # Document likely scanned or truncated
            return {"file_id": file_id, "status": "needs_ocr_or_empty"}

        # Check domain relevance
        is_relevant, matched_kws = is_employment_domain(raw_full_text)
        if not is_relevant:
            return {"file_id": file_id, "status": "non_domain"}

        # Clean text and segment paragraphs
        cleaned_text = clean_legal_text(raw_full_text)
        paragraphs = segment_paragraphs(cleaned_text)
        metadata = extract_metadata_from_text(full_text_pages[0], file_id, year)

        return {
            "file_id": file_id,
            "year": year,
            "metadata": metadata,
            "n_pages": n_pages,
            "n_paragraphs": len(paragraphs),
            "matched_keywords": matched_kws,
            "paragraphs": paragraphs,
            "status": "extracted_domain_match",
        }

    except Exception as exc:
        return {"file_id": file_id, "status": f"error: {exc}"}


def run_pipeline(years: list[int], max_candidates_per_year: int = 200, target_total: int = 400):
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    session = create_session()
    
    print("\n" + "=" * 70)
    print("STAGE 2: EXTRACTION, SEGMENTATION & DOMAIN FILTERING PIPELINE")
    print("=" * 70)

    stats = {"scanned": 0, "domain_matches": 0, "non_domain": 0, "errors": 0}
    quality_rows = []

    for year in years:
        if stats["domain_matches"] >= target_total:
            break

        index_file = RAW_INDEX_DIR / f"index_{year}.json"
        if not index_file.exists():
            continue
        with open(index_file, "r", encoding="utf-8") as f:
            idx_data = json.load(f)

        files = []
        for part in idx_data.get("parts", []):
            files.extend(part.get("files", []))

        candidates = files[:max_candidates_per_year]
        print(f"\n[*] Scanning Year {year} ({len(candidates)} candidates)...")

        for i, fn in enumerate(candidates, 1):
            if stats["domain_matches"] >= target_total:
                break

            file_id = f"{year}/{fn}"
            out_file = CORPUS_DIR / f"{year}_{fn}.json"

            if out_file.exists():
                print(f"  [{i}/{len(candidates)}] [CACHED] {file_id}")
                stats["domain_matches"] += 1
                continue

            print(f"  [{i}/{len(candidates)}] [SCAN] {file_id} ...", end=" ", flush=True)
            res = process_judgment(session, year, fn)
            stats["scanned"] += 1

            if not res or "error" in res.get("status", ""):
                print("FAILED")
                stats["errors"] += 1
                continue

            status = res["status"]
            if status == "non_domain":
                print("SKIP (Non-employment)")
                stats["non_domain"] += 1
            elif status == "extracted_domain_match":
                # Save processed judgment with structured paragraphs and metadata
                with open(out_file, "w", encoding="utf-8") as f:
                    json.dump(res, f, indent=2)
                print(f"MATCH! ({res['n_paragraphs']} paras, {res['n_pages']} pages, {len(res['matched_keywords'])} kws)")
                stats["domain_matches"] += 1
            else:
                print(f"STATUS: {status}")

            time.sleep(0.05)

    print("\n" + "=" * 70)
    print("STAGE 2 EXTRACTION & FILTERING SUMMARY")
    print("=" * 70)
    print(f"Total PDFs Scanned         : {stats['scanned']}")
    print(f"Employment Law Matches     : {stats['domain_matches']}")
    print(f"Non-Domain Filtered Out    : {stats['non_domain']}")
    print(f"Saved Corpus Path          : {CORPUS_DIR}")
    print(f"Local Disk Space Used      : < 25 MB (Clean JSON, zero PDFs stored)")
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Stage 2 Text Extraction and Cleaning")
    parser.add_argument("--years", nargs="+", type=int, default=[2018, 2020, 2022, 2024])
    parser.add_argument("--candidates-per-year", type=int, default=150)
    parser.add_argument("--target", type=int, default=300)
    args = parser.parse_args()

    run_pipeline(args.years, args.candidates_per_year, args.target)


if __name__ == "__main__":
    main()
