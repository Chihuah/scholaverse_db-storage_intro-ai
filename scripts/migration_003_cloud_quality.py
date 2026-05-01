"""Migration 003 (db-storage): add cloud_quality column to generation_metadata.

Idempotent. Run on vm-db-storage:
    /home/chihuah/db-storage/venv/bin/python _migration_003_cloud_quality.py
"""

import sqlite3
import sys

DB_PATH = "/data/db-storage.sqlite3"


def main() -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        try:
            conn.execute(
                "ALTER TABLE generation_metadata ADD COLUMN cloud_quality TEXT"
            )
            print("OK: ADD COLUMN cloud_quality TEXT")
        except sqlite3.OperationalError as exc:
            print(f"SKIP: {exc}")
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
