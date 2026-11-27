"""
pipeline/05_ingest_incremental.py
=================================
Phase 3B: Safe Incremental Database Ingestion Pipeline
Ingests ONLY newly extracted judgments from data/interim/corpus/ that are not yet
present in PostgreSQL `judgments`, preserving existing records, versions, and chunks.
"""

import csv
import json
import sys
from pathlib import Path
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib import import_module

from chunking import chunk_judgment_paragraphs

_ingest_mod = import_module("05_ingest")
extract_statutes = _ingest_mod.extract_statutes

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"
CORPUS_DIR = Path("data/interim/corpus")
MANIFEST_PATHS = [Path("data/manifest.csv"), Path("data/manifest_v2.csv")]


def load_all_manifests() -> dict[str, dict]:
    lookup = {}
    for mpath in MANIFEST_PATHS:
        if not mpath.exists():
            continue
        with open(mpath, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                lookup[row["file_id"]] = row
    return lookup


def ingest_incremental():
    files = sorted(CORPUS_DIR.glob("*.json"))
    if not files:
        print("[-] No corpus files found in data/interim/corpus/.")
        return

    manifest_lookup = load_all_manifests()
    conn = psycopg.connect(DB_URL)

    with conn.cursor() as cur:
        cur.execute("SELECT id FROM courts WHERE name = 'Supreme Court of India';")
        court_row = cur.fetchone()
        court_id = court_row[0] if court_row else 1

        cur.execute("SELECT id FROM judgments;")
        existing_ids = {row[0] for row in cur.fetchall()}

        new_files = []
        for f in files:
            with open(f, "r", encoding="utf-8") as jf:
                d = json.load(jf)
            if d["file_id"] not in existing_ids:
                new_files.append((f, d))

        print("\n" + "=" * 70)
        print(f"PHASE 3B: INCREMENTAL INGESTION ({len(new_files)} new, {len(existing_ids)} existing skipped)")
        print("=" * 70)

        if not new_files:
            print("[+] Database is already up-to-date. No new judgments to ingest.")
            conn.close()
            return

        cur.execute(
            """
            INSERT INTO ingestion_jobs (job_type, status, items_processed, items_failed, details)
            VALUES ('corpus_expansion_v2', 'running', 0, 0, %s) RETURNING id;
            """,
            [json.dumps({"new_files": len(new_files), "existing_skipped": len(existing_ids)})],
        )
        job_id = cur.fetchone()[0]
        conn.commit()

        processed_count = 0
        total_chunks = 0
        total_statutes = 0

        for _, d in new_files:
            file_id = d["file_id"]
            meta = d.get("metadata", {})
            title = meta.get("title") or file_id
            bench = meta.get("bench", "")
            appeal_no = meta.get("appeal_no", "")
            year = d.get("year", 2022)
            paragraphs = d.get("paragraphs", [])
            full_clean_text = "\n\n".join(p.get("text", "") for p in paragraphs)

            # 1. Insert judgment
            cur.execute(
                """
                INSERT INTO judgments (id, court_id, title, bench, appeal_no, language, numbering_reliable)
                VALUES (%s, %s, %s, %s, %s, 'English', TRUE);
                """,
                (file_id, court_id, title, bench, appeal_no),
            )

            # 2. Insert judgment_version
            manifest_row = manifest_lookup.get(file_id, {})
            raw_sha = manifest_row.get("sha256", "sha256_unrecorded")
            cur.execute(
                """
                INSERT INTO judgment_versions (judgment_id, clean_text, raw_sha256, extractor)
                VALUES (%s, %s, %s, 'pymupdf_stream');
                """,
                (file_id, full_clean_text, raw_sha),
            )

            # 3. Insert source_provenance
            source_url = manifest_row.get("source_url") or (
                f"https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year={year}/english/{Path(file_id).name}"
            )
            size_bytes = int(manifest_row.get("size_bytes", 0) or 0)
            cur.execute(
                """
                INSERT INTO source_provenance (judgment_id, source_url, sha256, size_bytes, licence, attribution)
                VALUES (%s, %s, %s, %s, 'CC-BY-4.0', 'Indian Supreme Court Judgments (AWS Open Data)');
                """,
                (file_id, source_url, raw_sha, size_bytes),
            )

            # 4. Extract and insert statutes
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

            # 5. Chunk and insert
            chunks = chunk_judgment_paragraphs(paragraphs)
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
    print(f"PHASE 3B INGESTION COMPLETE: +{processed_count} judgments, +{total_chunks} chunks, +{total_statutes} statutes")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    ingest_incremental()
