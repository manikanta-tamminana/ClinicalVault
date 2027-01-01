"""Command-line workflows using only the Python standard library."""

from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

from clinicalvault.domain.cohort import qualifying_count, released_count
from clinicalvault.ingestion.pipeline import ingest


def create_demo(output: Path, include_bad_inputs: bool = False) -> None:
    """Create a tiny deterministic synthetic fixture."""
    output.mkdir(parents=True, exist_ok=True)
    (output / "patients.csv").write_text(
        "Id,BIRTHDATE\n" + "".join(f"demo-{i},1980-01-01\n" for i in range(1, 12))
    )
    (output / "conditions.csv").write_text(
        "PATIENT,CODE,START,STOP\n"
        + "".join(f"demo-{i},44054006,2020-01-01,\n" for i in range(1, 12))
    )
    medication_rows = "".join(
        f"demo-{i},860975,metformin 500 MG,2020-02-01,\n" for i in range(1, 12)
    )
    if include_bad_inputs:
        medication_rows += "unknown-demo-patient,860975,metformin,2020-02-01,\n"
    (output / "medications.csv").write_text(
        "PATIENT,CODE,DESCRIPTION,START,STOP\n" + medication_rows
    )
    observation_rows = "".join(f"demo-{i},4548-4,2020-02-02,6.0,%\n" for i in range(1, 12))
    if include_bad_inputs:
        observation_rows += "demo-1,4548-4,not-a-date,6.0,%\n"
        observation_rows += "demo-2,4548-4,2020-02-03,6.0,mmol/mol\n"
    (output / "observations.csv").write_text("PATIENT,CODE,DATE,VALUE,UNITS\n" + observation_rows)
    print(f"Created synthetic fixture at {output}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="clinicalvault")
    sub = parser.add_subparsers(dest="command", required=True)
    fixture = sub.add_parser("create-demo", help="create synthetic generated test inputs")
    fixture.add_argument("--output", type=Path, default=Path("demo-fixture"))
    fixture.add_argument("--include-bad-inputs", action="store_true")
    ingest_parser = sub.add_parser("ingest-data", help="ingest the four local CSV files")
    ingest_parser.add_argument("--data-dir", type=Path, required=True)
    ingest_parser.add_argument("--database", type=Path, default=Path("clinicalvault.sqlite3"))
    ingest_parser.add_argument("--key-env", default="CLINICALVAULT_HMAC_KEY")
    args = parser.parse_args()
    if args.command == "create-demo":
        create_demo(args.output, args.include_bad_inputs)
        return
    secret = os.getenv(args.key_env)
    if secret is None:
        parser.error(f"Set {args.key_env} to a secret of at least 32 characters")
    result = ingest(args.data_dir, args.database, secret.encode())
    print(result)
    with sqlite3.connect(args.database) as connection:
        print({"canonical_research": released_count(qualifying_count(connection))})
        reasons = dict(
            connection.execute(
                "SELECT reason_code,COUNT(*) FROM row_dispositions "
                "WHERE disposition='removed' GROUP BY reason_code ORDER BY reason_code"
            ).fetchall()
        )
        if reasons:
            print({"removed_rows_by_safe_reason": reasons})


if __name__ == "__main__":
    main()
