"""Independently cross-check the canonical cohort against the local source CSVs."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

from clinicalvault.domain.cohort import qualifying_count, released_count


def written_date(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    if len(value) == 10:
        return date.fromisoformat(value)
    return datetime.fromisoformat(value).date()


def source_rows(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        yield from csv.DictReader(handle)


def reference_count(data_dir: Path, drug_codes: dict[str, str]) -> int:
    births: dict[str, date] = {}
    for row in source_rows(data_dir / "patients.csv"):
        birth = written_date(row["BIRTHDATE"])
        if birth is not None:
            births[row["Id"]] = birth

    diagnosis_patients = {
        row["PATIENT"]
        for row in source_rows(data_dir / "conditions.csv")
        if row["CODE"] == "44054006"
    }

    first_start: dict[str, date] = {}
    for row in source_rows(data_dir / "medications.csv"):
        patient = row["PATIENT"]
        if patient not in births:
            continue
        description = " ".join((row.get("DESCRIPTION") or "").casefold().split())
        is_metformin = drug_codes.get((row.get("CODE") or "").strip()) == "metformin" or bool(
            re.search(r"\bmetformin\b", description, re.IGNORECASE)
        )
        if not is_metformin:
            continue
        start = written_date(row["START"])
        stop = written_date(row.get("STOP") or "")
        if start is None or start < births[patient] or (stop is not None and stop < start):
            continue
        prior = first_start.get(patient)
        if prior is None or start < prior:
            first_start[patient] = start

    qualifying: set[str] = set()
    for row in source_rows(data_dir / "observations.csv"):
        patient = row["PATIENT"]
        first = first_start.get(patient)
        if first is None or patient not in diagnosis_patients:
            continue
        if row["CODE"] != "4548-4" or row["UNITS"].strip() != "%":
            continue
        observed = written_date(row["DATE"])
        if observed is None or observed <= first or observed < births[patient]:
            continue
        try:
            value = float(row["VALUE"])
        except ValueError:
            continue
        if math.isfinite(value) and 5.7 < value <= 100:
            birth = births[patient]
            age = first.year - birth.year - ((first.month, first.day) < (birth.month, birth.day))
            if age >= 18:
                qualifying.add(patient)
    return len(qualifying)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    drug_map: dict[str, str] = json.loads(
        (root / "configs" / "drug_mapping.json").read_text(encoding="utf-8")
    )["rxnorm_to_generic"]
    reference = reference_count(args.data_dir, drug_map)
    with sqlite3.connect(f"file:{args.database}?mode=ro", uri=True) as connection:
        stored = qualifying_count(connection)
    if reference != stored:
        raise SystemExit(
            "Full-data reference cross-check failed. No patient-level detail is shown."
        )
    print({"reference_cross_check": "MATCH", "release": released_count(reference)})


if __name__ == "__main__":
    main()
