"""
pipeline/03_migrate.py
Applies all SQL migrations from db/migrations/ in sequential order.
"""

from pathlib import Path
import psycopg

DB_URL = "postgresql://vidhi:vidhilens_dev_password@localhost:5432/vidhilens"
MIGRATIONS_DIR = Path("db/migrations")


def run_migrations():
    print(f"[*] Connecting to {DB_URL}...")
    conn = psycopg.connect(DB_URL)
    files = sorted(list(MIGRATIONS_DIR.glob("*.sql")))
    print(f"[*] Found {len(files)} migration files.")

    for sql_file in files:
        print(f"    [-->] Executing {sql_file.name} ...", end=" ", flush=True)
        with open(sql_file, "r", encoding="utf-8") as f:
            sql = f.read()
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
        print("OK")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;"
        )
        tables = [r[0] for r in cur.fetchall()]
        print(f"\n[+] Verified Public Tables: {tables}")

    conn.close()


if __name__ == "__main__":
    run_migrations()
