"""Local privacy and row-reconciliation audit that emits aggregate results only."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sqlite3
from pathlib import Path

DIRECT_FIELDS = ("Id", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN", "ADDRESS", "ZIP")
TABLE_FIELDS = {
    "patients": ("patient_key", "birth_date"),
    "conditions": ("patient_key", "code", "start_date"),
    "medications": ("patient_key", "code", "description", "start_date"),
    "observations": ("patient_key", "code", "test_date", "text_value", "unit"),
}
FILES = ("patients.csv", "conditions.csv", "medications.csv", "observations.csv")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    direct_values: set[str] = set()
    source_rows: dict[str, int] = {}
    for filename in FILES:
        total = 0
        with (args.data_dir / filename).open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            for row in reader:
                total += 1
                if filename == "patients.csv":
                    direct_values.update(
                        value.strip()
                        for field in DIRECT_FIELDS
                        if (value := (row.get(field) or "").strip())
                    )
        source_rows[filename] = total

    direct_matches = 0
    connection = sqlite3.connect(f"file:{args.database}?mode=ro", uri=True)
    try:
        for table, columns in TABLE_FIELDS.items():
            column_sql = ",".join(columns)
            for row in connection.execute(f"SELECT {column_sql} FROM {table}"):
                direct_matches += sum(
                    1 for value in row if isinstance(value, str) and value in direct_values
                )
        dispositions = dict(
            connection.execute(
                "SELECT source_file,COUNT(*) FROM row_dispositions GROUP BY source_file"
            ).fetchall()
        )
        fk_violations = len(connection.execute("PRAGMA foreign_key_check").fetchall())
        context = connection.execute(
            "SELECT source_manifest FROM ingestion_context WHERE singleton=1"
        ).fetchone()
        run_status = connection.execute(
            "SELECT status FROM ingestion_runs ORDER BY started_at DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()

    accounting_matches = all(source_rows[file] == dispositions.get(file, 0) for file in FILES)
    report = {
        "source_rows_match_dispositions": accounting_matches,
        "source_rows": source_rows,
        "disposition_rows": dispositions,
        "direct_identifier_exact_matches_in_normalized_store": direct_matches,
        "foreign_key_violation_count": fk_violations,
        "database_owner_only_mode": (os.stat(args.database).st_mode & 0o777) == 0o600,
        "ingestion_complete": bool(run_status and run_status[0] == "complete" and context),
    }
    print(json.dumps(report, sort_keys=True))
    if (
        not accounting_matches
        or direct_matches
        or fk_violations
        or not report["database_owner_only_mode"]
        or not report["ingestion_complete"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
