"""Migration 001: add cloud-generation columns to generation_metadata.

Idempotent — re-running has no effect after first success.
Run on vm-db-storage:
    /home/chihuah/db-storage/venv/bin/python _migration_001_cloud_metadata.py
"""

import sqlite3
import sys

DB_PATH = "/data/db-storage.sqlite3"

MIGRATIONS = [
    "ALTER TABLE generation_metadata ADD COLUMN backend_used TEXT NOT NULL DEFAULT 'local'",
    "ALTER TABLE generation_metadata ADD COLUMN cloud_model TEXT",
    "ALTER TABLE generation_metadata ADD COLUMN cloud_mode TEXT",
    "ALTER TABLE generation_metadata ADD COLUMN fallback_from_cloud INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE generation_metadata ADD COLUMN cloud_error TEXT",
    "ALTER TABLE generation_metadata ADD COLUMN reference_card_id INTEGER",
]


def main() -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        rows_meta = conn.execute("SELECT COUNT(*) FROM generation_metadata").fetchone()[0]
        rows_img = conn.execute("SELECT COUNT(*) FROM images").fetchone()[0]
        print(f"Pre-migration rows: generation_metadata={rows_meta}, images={rows_img}")

        for sql in MIGRATIONS:
            try:
                conn.execute(sql)
                print(f"OK: {sql}")
            except sqlite3.OperationalError as exc:
                print(f"SKIP: {sql} -> {exc}")

        conn.commit()

        print("\n--- new schema ---")
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='generation_metadata'"
        ).fetchone()
        if row:
            print(row[0])
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
