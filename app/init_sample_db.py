"""Initialize a sample SQLite worker database with demo entries (no real employee data)."""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "database_pltmg.db")

SAMPLE_WORKERS = [
    ("10000001", "Demo Operator A"),
    ("10000002", "Demo Engineer B"),
    ("10000003", "Demo Technician C"),
]


def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS pekerja (
            id_pekerja TEXT PRIMARY KEY,
            nama TEXT NOT NULL
        )
        """
    )
    cursor.executemany(
        "INSERT OR IGNORE INTO pekerja (id_pekerja, nama) VALUES (?, ?)",
        SAMPLE_WORKERS,
    )
    conn.commit()
    conn.close()
    print(f"Initialized sample worker database at {DB_PATH} ({len(SAMPLE_WORKERS)} demo records).")


if __name__ == "__main__":
    main()
