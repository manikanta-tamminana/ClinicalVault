"""Streaming CSV ingestion into an isolated local SQLite store."""

from __future__ import annotations

import csv
import hashlib
import hmac
import json
import math
import os
import re
import sqlite3
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

FILES = ("patients.csv", "conditions.csv", "medications.csv", "observations.csv")
CONFIG_DIR = Path(__file__).resolve().parents[3] / "configs"
LAB_UNITS = json.loads((CONFIG_DIR / "lab_units.json").read_text(encoding="utf-8"))["mappings"]
DRUG_MAP = json.loads((CONFIG_DIR / "drug_mapping.json").read_text(encoding="utf-8"))[
    "rxnorm_to_generic"
]
DDL = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS patients(patient_key TEXT PRIMARY KEY, birth_date TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS conditions(patient_key TEXT NOT NULL REFERENCES patients, code TEXT NOT NULL, start_date TEXT, event_hash TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS medications(patient_key TEXT NOT NULL REFERENCES patients, code TEXT, description TEXT, start_date TEXT, is_metformin INTEGER NOT NULL, event_hash TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS observations(patient_key TEXT NOT NULL REFERENCES patients, code TEXT NOT NULL, test_date TEXT NOT NULL, numeric_value REAL, text_value TEXT, unit TEXT NOT NULL, event_hash TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS ingestion_runs(run_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, status TEXT NOT NULL, source_manifest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ingestion_context(singleton INTEGER PRIMARY KEY CHECK(singleton=1), source_manifest TEXT NOT NULL, key_check TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS row_dispositions(run_id TEXT NOT NULL, source_file TEXT NOT NULL, row_number INTEGER NOT NULL, disposition TEXT NOT NULL, reason_code TEXT NOT NULL, PRIMARY KEY(run_id,source_file,row_number));
CREATE INDEX IF NOT EXISTS ix_conditions_code_patient ON conditions(code,patient_key);
CREATE INDEX IF NOT EXISTS ix_observation_cohort ON observations(code,unit,test_date,patient_key,numeric_value);
CREATE INDEX IF NOT EXISTS ix_medication_cohort ON medications(is_metformin,patient_key,start_date);
"""


class InputError(ValueError):
    """Safe input-contract error."""


def field(row: dict[str, str], *names: str) -> str:
    normalized = {
        key.strip().upper(): (value or "").strip() for key, value in row.items() if key is not None
    }
    for name in names:
        if name.upper() in normalized:
            return normalized[name.upper()]
    return ""


def calendar_date(value: str) -> str | None:
    """Parse date/timestamp while preserving the written calendar date."""
    if not value:
        return None
    value = value.strip()
    try:
        if len(value) == 10:
            return date.fromisoformat(value).isoformat()
        # Validate the complete timestamp while retaining its written local date.
        return datetime.fromisoformat(value).date().isoformat()
    except ValueError as exc:
        raise InputError("INVALID_DATE") from exc


def patient_key(source_id: str, secret: bytes) -> str:
    if not source_id:
        raise InputError("MISSING_PATIENT_ID")
    return hmac.new(
        secret, b"clinicalvault:patient:v1:" + source_id.encode(), hashlib.sha256
    ).hexdigest()


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def file_digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def rows(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            if not reader.fieldnames:
                raise InputError("MALFORMED_HEADER")
            yield from ((number, row) for number, row in enumerate(reader, 2))
    except (UnicodeDecodeError, csv.Error) as exc:
        raise InputError("MALFORMED_CSV") from exc


def ingest(data_dir: Path, database: Path, secret: bytes) -> dict[str, object]:
    if len(secret) < 32:
        raise InputError("PSEUDONYM_KEY_TOO_SHORT")
    missing = [name for name in FILES if not (data_dir / name).is_file()]
    if missing:
        raise InputError("MISSING_REQUIRED_FILE")
    database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if database.exists():
        os.chmod(database, 0o600)
    else:
        descriptor = os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
    manifest = "|".join(f"{name}:{file_digest(data_dir / name)}" for name in FILES)
    run_id = hashlib.sha256(manifest.encode()).hexdigest()[:24]
    key_check = hmac.new(
        secret, b"clinicalvault:environment-key-check:v1", hashlib.sha256
    ).hexdigest()
    con = sqlite3.connect(database)
    con.execute("PRAGMA foreign_keys=ON")
    try:
        con.executescript(DDL)
        context = con.execute(
            "SELECT source_manifest,key_check FROM ingestion_context WHERE singleton=1"
        ).fetchone()
        if context is not None:
            if context[1] != key_check:
                raise InputError("KEY_MISMATCH_REQUIRES_FRESH_DATABASE")
            if context[0] != manifest:
                raise InputError("DATASET_MISMATCH_REQUIRES_FRESH_DATABASE")
            if con.execute("SELECT 1 FROM ingestion_runs WHERE run_id=?", (run_id,)).fetchone():
                return {"run_id": run_id, "status": "already_ingested"}
        con.execute("BEGIN IMMEDIATE")
        con.execute("INSERT INTO ingestion_context VALUES(1,?,?)", (manifest, key_check))
        con.execute(
            "INSERT INTO ingestion_runs VALUES(?,?,?,?)",
            (run_id, datetime.now(UTC).isoformat(), "running", manifest),
        )
        counts: dict[str, dict[str, int]] = {}
        known: set[str] = set()
        source_ids_by_key: dict[str, str] = {}
        birth_dates_by_key: dict[str, str] = {}
        for filename in FILES:
            counts[filename] = {"accepted": 0, "rejected": 0, "duplicate": 0}
            for number, row in rows(data_dir / filename):
                reason = "ACCEPTED"
                try:
                    if filename == "patients.csv":
                        raw = field(row, "Id")
                        key = patient_key(raw, secret)
                        prior_source_id = source_ids_by_key.get(key)
                        if prior_source_id is not None and prior_source_id != raw:
                            raise InputError("PSEUDONYM_COLLISION")
                        birth = calendar_date(field(row, "BIRTHDATE"))
                        if birth is None:
                            raise InputError("MISSING_BIRTH_DATE")
                        if birth > datetime.now(UTC).date().isoformat():
                            raise InputError("FUTURE_BIRTH_DATE")
                        con.execute("INSERT INTO patients VALUES(?,?)", (key, birth))
                        source_ids_by_key[key] = raw
                        birth_dates_by_key[key] = birth
                        known.add(key)
                    else:
                        key = patient_key(field(row, "PATIENT"), secret)
                        if key not in known:
                            raise InputError("UNKNOWN_PATIENT")
                        if filename == "conditions.csv":
                            code = field(row, "CODE")
                            if not code:
                                raise InputError("MISSING_CODE")
                            start = calendar_date(field(row, "START"))
                            stop = calendar_date(field(row, "STOP"))
                            if start and start < birth_dates_by_key[key]:
                                raise InputError("INVALID_DATE_RELATIONSHIP")
                            if start and stop and stop < start:
                                raise InputError("INVALID_DATE_RELATIONSHIP")
                            event = digest(
                                key,
                                code,
                                field(row, "ENCOUNTER"),
                                start or "",
                                stop or "",
                            )
                            con.execute(
                                "INSERT INTO conditions VALUES(?,?,?,?)", (key, code, start, event)
                            )
                        elif filename == "medications.csv":
                            code, desc = field(row, "CODE"), field(row, "DESCRIPTION")
                            if not code:
                                raise InputError("MISSING_CODE")
                            start = calendar_date(field(row, "START"))
                            if not start:
                                raise InputError("MISSING_START_DATE")
                            stop = calendar_date(field(row, "STOP"))
                            if start < birth_dates_by_key[key] or (stop and stop < start):
                                raise InputError("INVALID_DATE_RELATIONSHIP")
                            generic_name = DRUG_MAP.get(code)
                            metformin = int(
                                generic_name == "metformin"
                                or bool(re.search(r"\bmetformin\b", desc, re.IGNORECASE))
                            )
                            normalized_name = (
                                "metformin" if metformin else " ".join(desc.casefold().split())
                            )
                            event = digest(
                                key,
                                code,
                                field(row, "ENCOUNTER"),
                                normalized_name,
                                start,
                                stop or "",
                            )
                            con.execute(
                                "INSERT INTO medications VALUES(?,?,?,?,?,?)",
                                (key, code, normalized_name, start, metformin, event),
                            )
                        else:
                            code = field(row, "CODE")
                            if not code:
                                raise InputError("MISSING_CODE")
                            test_date = calendar_date(field(row, "DATE", "START"))
                            if test_date is None:
                                raise InputError("MISSING_LAB_DATE")
                            value = field(row, "VALUE")
                            unit = field(row, "UNITS").strip()
                            mapping = LAB_UNITS.get(code, {}).get(unit)
                            if mapping is None:
                                if code == "4548-4":
                                    raise InputError("UNSUPPORTED_HBA1C_UNIT")
                                raise InputError("UNMAPPED_LAB_CODE_UNIT")
                            if "reason" in mapping:
                                raise InputError(str(mapping["reason"]))
                            if not value:
                                raise InputError("MISSING_LAB_VALUE")
                            if test_date < birth_dates_by_key[key]:
                                raise InputError("INVALID_DATE_RELATIONSHIP")
                            try:
                                parsed_number = float(value)
                            except ValueError:
                                number_value = None
                                text_value = value
                            else:
                                if not math.isfinite(parsed_number):
                                    raise InputError("INVALID_NUMERIC_VALUE")
                                number_value = parsed_number * float(mapping["factor"])
                                text_value = None
                            normalized_unit = str(mapping["canonical_unit"])
                            if code == "4548-4":
                                if number_value is None:
                                    raise InputError("INVALID_NUMERIC_VALUE")
                                if not 0 <= number_value <= 100:
                                    raise InputError("INVALID_LAB_RANGE")
                            event = digest(
                                key,
                                code,
                                field(row, "ENCOUNTER"),
                                test_date,
                                str(number_value) if number_value is not None else text_value or "",
                                normalized_unit,
                            )
                            con.execute(
                                "INSERT INTO observations VALUES(?,?,?,?,?,?,?)",
                                (
                                    key,
                                    code,
                                    test_date,
                                    number_value,
                                    text_value,
                                    normalized_unit,
                                    event,
                                ),
                            )
                    counts[filename]["accepted"] += 1
                except sqlite3.IntegrityError:
                    reason = (
                        "DUPLICATE_EVENT" if filename != "patients.csv" else "DUPLICATE_PATIENT"
                    )
                    counts[filename]["duplicate"] += 1
                except InputError as exc:
                    reason = str(exc)
                    counts[filename]["rejected"] += 1
                con.execute(
                    "INSERT INTO row_dispositions VALUES(?,?,?,?,?)",
                    (
                        run_id,
                        filename,
                        number,
                        "accepted" if reason == "ACCEPTED" else "removed",
                        reason,
                    ),
                )
        con.execute("UPDATE ingestion_runs SET status='complete' WHERE run_id=?", (run_id,))
        con.commit()
        return {"run_id": run_id, "status": "complete", "rows": counts}
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
