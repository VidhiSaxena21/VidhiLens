"""
pipeline/05_ingest.py
=====================
Stage 3: End-to-End Database Ingestion Pipeline
Loads parsed corpus from data/interim/corpus/ into PostgreSQL + pgvector:
1. Registers Ingestion Job in `ingestion_jobs`
2. Upserts `judgments`
3. Stores full clean text in `judgment_versions`
4. Records provenance in `source_provenance` (linking to data/manifest.csv)
5. Extracts and stores statutory references in `judgment_statutes`
6. Computes paragraph-aligned chunks and inserts into `judgment_chunks` (populating FTS tsvector)
"""

import csv
import json
import re
from pathlib import Path
from datetime import datetime, timezone
import psycopg

from chunking import chunk_judgment_paragraphs

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"
CORPUS_DIR = Path("data/interim/corpus")
MANIFEST_PATH = Path("data/manifest.csv")

# Known Statutory Patterns in Indian Law
STATUTE_PATTERNS = [
    (r"\b(?:Section|Sec\.?)\s*(\d+[A-Za-z]*(?:\(\d+\))*(?:\([a-z]+\))*)\s+of\s+(?:the\s+)?(Industrial\s+Disputes\s+Act(?:,\s*\d{4})?)", "Industrial Disputes Act, 1947"),
    (r"\b(?:Section|Sec\.?)\s*(\d+[A-Za-z]*(?:\(\d+\))*(?:\([a-z]+\))*)\s+of\s+(?:the\s+)?(Code\s+of\s+Civil\s+Procedure(?:,\s*\d{4})?)", "Code of Civil Procedure, 1908"),
    (r"\b(?:Section|Sec\.?)\s*(\d+[A-Za-z]*(?:\(\d+\))*(?:\([a-z]+\))*)\s+of\s+(?:the\s+)?(Indian\s+Penal\s+Code(?:,\s*\d{4})?)", "Indian Penal Code, 1860"),
    (r"\bArticle\s*(311(?:\(\d+\))*)\b", "Constitution of India, Article 311"),
    (r"\bArticle\s*(226|32|14|16|21)\b", "Constitution of India"),
]


def load_manifest_lookup() -> dict[str, dict]:
    if not MANIFEST_PATH.exists():
        return {}
    lookup = {}
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            lookup[row["file_id"]] = row
    return lookup


def extract_statutes(text: str) -> list[tuple[str, str]]:
    """Extracts (act_name, section_ref) from text."""
    statutes = set()
    for pattern, default_act in STATUTE_PATTERNS:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for m in matches:
            sec = m.group(1).strip()
            act = m.group(2).strip() if len(m.groups()) > 1 and m.group(2) else default_act
            statutes.add((act, sec))
    return list(statutes)


def ingest_corpus():
    files = list(CORPUS_DIR.glob("*.json"))
    if not files:
        print("[-] No corpus files found to ingest. Run Stage 2 extraction first.")
        return

    print("\n" + "=" * 70)
    print(f"STAGE 3: INGESTING {len(files)} JUDGMENTS INTO POSTGRESQL")
    print("=" * 70)

    manifest_lookup = load_manifest_lookup()
    conn = psycopg.connect(DB_URL)

    with conn.cursor() as cur:
        # 1. Fetch Court ID for Supreme Court of India
        cur.execute("SELECT id FROM courts WHERE name = 'Supreme Court of India';")
        court_row = cur.fetchone()
        court_id = court_row[0] if court_row else 1

        # 2. Register Ingestion Job
        cur.execute(
            """
            INSERT INTO ingestion_jobs (job_type, status, items_processed, items_failed, details)
            VALUES ('corpus_ingestion', 'running', 0, 0, %s) RETURNING id;
            """,
            [json.dumps({"total_files": len(files)})],
        )
        job_id = cur.fetchone()[0]
        conn.commit()

        processed_count = 0
        total_chunks = 0
        total_statutes = 0

        for f in files:
            with open(f, "r", encoding="utf-8") as jf:
                d = json.load(jf)

            file_id = d["file_id"]
            meta = d.get("metadata", {})
            title = meta.get("title") or file_id
            bench = meta.get("bench", "")
            appeal_no = meta.get("appeal_no", "")
            year = d.get("year", 2022)
            paragraphs = d.get("paragraphs", [])

            # Reconstruct clean text
            full_clean_text = "\n\n".join(p.get("text", "") for p in paragraphs)

            # A. Upsert Judgment
            cur.execute(
                """
                INSERT INTO judgments (id, court_id, title, bench, appeal_no, language, numbering_reliable)
                VALUES (%s, %s, %s, %s, %s, 'English', TRUE)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    bench = EXCLUDED.bench,
                    appeal_no = EXCLUDED.appeal_no,
                    updated_at = NOW();
                """,
                (file_id, court_id, title, bench, appeal_no),
            )

            # B. Insert Judgment Version
            manifest_row = manifest_lookup.get(file_id, {})
            raw_sha = manifest_row.get("sha256", "sha256_unrecorded")
            cur.execute(
                """
                INSERT INTO judgment_versions (judgment_id, clean_text, raw_sha256, extractor)
                VALUES (%s, %s, %s, 'pymupdf_stream');
                """,
                (file_id, full_clean_text, raw_sha),
            )

            # C. Insert Provenance
            source_url = manifest_row.get("source_url") or f"https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year={year}/english/{Path(file_id).name}"
            size_bytes = int(manifest_row.get("size_bytes", 0))
            cur.execute(
                """
                INSERT INTO source_provenance (judgment_id, source_url, sha256, size_bytes, licence, attribution)
                VALUES (%s, %s, %s, %s, 'CC-BY-4.0', 'Indian Supreme Court Judgments (AWS Open Data)')
                ON CONFLICT DO NOTHING;
                """,
                (file_id, source_url, raw_sha, size_bytes),
            )

            # D. Extract and Insert Statutes
            statutes = extract_statutes(full_clean_text)
            for act_name, sec_ref in statutes:
                cur.execute(
                    """
                    INSERT INTO judgment_statutes (judgment_id, act_name, section_ref)
                    VALUES (%s, %s, %s);
                    """,
                    (file_id, act_name, sec_ref),
                )
                total_statutes += 1

            # E. Chunk and Insert
            chunks = chunk_judgment_paragraphs(paragraphs)
            # Remove previous chunks if re-ingesting
            cur.execute("DELETE FROM judgment_chunks WHERE judgment_id = %s;", (file_id,))
            for ch in chunks:
                cur.execute(
                    """
                    INSERT INTO judgment_chunks (judgment_id, chunk_index, para_start, para_end, chunk_text, token_count)
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (file_id, ch["chunk_index"], ch["para_start"], ch["para_end"], ch["chunk_text"], ch["token_count"]),
                )
                total_chunks += 1

            processed_count += 1
            print(f"  [+] Ingested: {file_id:32s} | {len(paragraphs):3d} paras -> {len(chunks):2d} chunks | {len(statutes)} statutes")

        # Complete Ingestion Job
        cur.execute(
            """
            UPDATE ingestion_jobs
            SET status = 'completed', items_processed = %s, finished_at = NOW()
            WHERE id = %s;
            """,
            (processed_count, job_id),
        )
        conn.commit()

    conn.close()
    print("\n" + "=" * 70)
    print("STAGE 3 INGESTION SUMMARY")
    print("=" * 70)
    print(f"Total Judgments Ingested : {processed_count}")
    print(f"Total Chunks Created     : {total_chunks}")
    print(f"Statutory Citations Saved: {total_statutes}")
    print(f"Database Target          : PostgreSQL + pgvector (Container vidhilens_db)")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    ingest_corpus()
