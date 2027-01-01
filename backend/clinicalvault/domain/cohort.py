"""Canonical, testable research cohort logic."""

from __future__ import annotations

import sqlite3
from datetime import date

SUPPRESSED = {
    "status": "SUPPRESSED",
    "message": "Result withheld by the minimum cohort-size policy.",
}


def age_on(birth_date: date, on_date: date) -> int:
    """Return exact age in years on a calendar date."""
    return (
        on_date.year
        - birth_date.year
        - ((on_date.month, on_date.day) < (birth_date.month, birth_date.day))
    )


def qualifying_count(connection: sqlite3.Connection) -> int:
    """Count distinct patients meeting the canonical research definition."""
    row = connection.execute("""
        WITH first_metformin AS (
          SELECT patient_key, MIN(start_date) AS first_date
          FROM medications WHERE is_metformin = 1 AND start_date IS NOT NULL
          GROUP BY patient_key
        )
        SELECT COUNT(DISTINCT fm.patient_key)
        FROM first_metformin fm
        JOIN patients p ON p.patient_key = fm.patient_key
        WHERE (CAST(strftime('%Y', fm.first_date) AS INTEGER) - CAST(strftime('%Y', p.birth_date) AS INTEGER)
          - (strftime('%m-%d', fm.first_date) < strftime('%m-%d', p.birth_date))) >= 18
          AND EXISTS (SELECT 1 FROM conditions c WHERE c.patient_key=fm.patient_key AND c.code='44054006')
          AND EXISTS (SELECT 1 FROM observations o WHERE o.patient_key=fm.patient_key
            AND o.code='4548-4' AND o.unit='%' AND o.numeric_value > 5.7 AND o.test_date > fm.first_date)
    """).fetchone()
    return int(row[0])


def released_count(count: int) -> dict[str, object]:
    """Apply the common threshold response. Exact sub-threshold values never escape."""
    if count < 10:
        return dict(SUPPRESSED)
    return {"status": "OK", "count": count, "minimum_cohort_size": 10}


ALLOWED_COMPARATORS = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "eq": "="}


def aggregate_count(
    connection: sqlite3.Connection,
    *,
    diagnosis_code: str | None = None,
    drug_code: str | None = None,
    lab_code: str | None = None,
    lab_unit: str | None = None,
    lab_operator: str | None = None,
    lab_threshold: float | None = None,
) -> int:
    """Count patients matching a finite diagnosis, RxNorm, and numeric-lab query."""
    if not any((diagnosis_code, drug_code, lab_code)):
        raise ValueError("At least one aggregate filter is required.")
    clauses: list[str] = []
    parameters: list[object] = []
    if diagnosis_code is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM conditions c WHERE c.patient_key=p.patient_key AND c.code=?)"
        )
        parameters.append(diagnosis_code)
    if drug_code is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM medications m WHERE m.patient_key=p.patient_key AND m.code=?)"
        )
        parameters.append(drug_code)
    if lab_code is not None:
        if lab_operator not in ALLOWED_COMPARATORS or lab_unit is None or lab_threshold is None:
            raise ValueError(
                "A lab filter requires an allowlisted comparator, unit, and threshold."
            )
        operator = ALLOWED_COMPARATORS[lab_operator]
        clauses.append(
            "EXISTS (SELECT 1 FROM observations o WHERE o.patient_key=p.patient_key "
            f"AND o.code=? AND o.unit=? AND o.numeric_value {operator} ?)"
        )
        parameters.extend((lab_code, lab_unit, lab_threshold))
    row = connection.execute(
        "SELECT COUNT(DISTINCT p.patient_key) FROM patients p WHERE " + " AND ".join(clauses),
        parameters,
    ).fetchone()
    return int(row[0])
