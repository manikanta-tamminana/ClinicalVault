import csv
import shutil
import sqlite3
from pathlib import Path

from clinicalvault.api import app as api_module
from clinicalvault.domain.cohort import qualifying_count, released_count
from clinicalvault.ingestion.pipeline import ingest, patient_key


def write_csv(path: Path, header: list[str], data: list[list[str]]) -> None:
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(data)


def fixture_dir(root: Path) -> Path:
    root.mkdir()
    write_csv(
        root / "patients.csv",
        ["Id", "BIRTHDATE"],
        [
            [f"p{i}", "2000-02-29" if i == 1 else ("2002-02-01" if i == 13 else "1980-01-01")]
            for i in range(1, 14)
        ],
    )
    write_csv(
        root / "conditions.csv",
        ["PATIENT", "CODE", "START", "STOP"],
        [[f"p{i}", "44054006", "2021-01-01", ""] for i in range(1, 14)],
    )
    meds = [
        [f"p{i}", "860975", "metformin 500 MG", "2018-02-28" if i == 1 else "2020-02-01", ""]
        for i in range(1, 14)
    ]
    meds += [
        ["orphan", "860975", "metformin", "2020-01-01", ""],
        ["p2", "860975", "metformin 500 MG", "2020-02-01", ""],
        ["p8", "860975", "metformin", "2020-01-01", "2019-12-31"],
    ]
    write_csv(root / "medications.csv", ["PATIENT", "CODE", "DESCRIPTION", "START", "STOP"], meds)
    obs = [[f"p{i}", "4548-4", "2020-02-02", "6.0", "%"] for i in range(1, 12)]
    obs += [
        ["p12", "4548-4", "2020-02-01", "9", "%"],
        ["p13", "4548-4", "2020-02-02", "6.0", "%"],
        ["p1", "4548-4", "2020-02-01", "9", "%"],
        ["p2", "4548-4", "not-a-date", "6", "%"],
        ["p3", "4548-4", "2020-02-03", "6", "mmol/mol"],
        ["p4", "4548-4", "2020-02-03", "", "%"],
        ["p5", "4548-4", "2020-02-03", "not-numeric", "%"],
        ["p7", "4548-4", "2020-02-03", "101", "%"],
        ["p13", "4548-4", "2001-12-31", "6", "%"],
        ["p2", "10834-0", "2020-02-03", "40", "g/L"],
        ["p2", "72166-2", "2020-02-03", "Never smoker", ""],
        ["p2", "6768-6", "2020-02-03", "20", "[iU]/L"],
        ["p2", "33914-3", "2020-02-03", "60", "mL/min"],
    ]
    write_csv(root / "observations.csv", ["PATIENT", "CODE", "DATE", "VALUE", "UNITS"], obs)
    return root


def test_ingest_and_canonical_boundaries(tmp_path: Path, api_request) -> None:
    source = fixture_dir(tmp_path / "csv")
    db = tmp_path / "vault.sqlite3"
    result = ingest(source, db, b"x" * 32)
    assert result["status"] == "complete"
    with sqlite3.connect(db) as con:
        # p1 is 17, p12 only has a same-day test, p13 qualifies exactly on their 18th birthday.
        assert qualifying_count(con) == 11
        assert released_count(qualifying_count(con))["count"] == 11
        reasons = {
            row[0]
            for row in con.execute(
                "SELECT reason_code FROM row_dispositions WHERE reason_code != 'ACCEPTED'"
            )
        }
        assert {
            "UNKNOWN_PATIENT",
            "INVALID_DATE",
            "UNSUPPORTED_HBA1C_UNIT",
            "MISSING_LAB_VALUE",
            "INVALID_NUMERIC_VALUE",
            "INVALID_LAB_RANGE",
            "INVALID_DATE_RELATIONSHIP",
            "DUPLICATE_EVENT",
            "INCOMPATIBLE_UNIT",
        } <= reasons
        assert (
            con.execute("SELECT COUNT(*) FROM row_dispositions").fetchone()[0] == 13 + 13 + 16 + 24
        )
        key = patient_key("p2", b"x" * 32)
        assert con.execute(
            "SELECT numeric_value,unit FROM observations WHERE patient_key=? AND code='10834-0'",
            (key,),
        ).fetchone() == (4.0, "g/dL")
        assert con.execute(
            "SELECT text_value,unit FROM observations WHERE patient_key=? AND code='72166-2'",
            (key,),
        ).fetchone() == ("Never smoker", "")
        assert con.execute(
            "SELECT numeric_value,unit FROM observations WHERE patient_key=? AND code='6768-6'",
            (key,),
        ).fetchone() == (20.0, "U/L")
    assert ingest(source, db, b"x" * 32)["status"] == "already_ingested"
    try:
        ingest(source, db, b"y" * 32)
    except ValueError as error:
        assert str(error) == "KEY_MISMATCH_REQUIRES_FRESH_DATABASE"
    else:
        raise AssertionError("key rotation reused an existing database")
    assert db.stat().st_mode & 0o777 == 0o600
    assert b"x" * 32 not in db.read_bytes()
    api_module.DB_PATH = db
    assert api_request("GET", "/api/v1/research/canonical").json()["count"] == 11
    assert (
        api_request("POST", "/api/v1/cohorts/query", {"diagnosis_code": "44054006"}).json()["count"]
        == 13
    )
    assert (
        api_request("POST", "/api/v1/cohorts/query", {"drug_code": "860975"}).json()["count"] == 13
    )
    lab_filter = {
        "lab_code": "4548-4",
        "lab_unit": "%",
        "lab_operator": "gt",
        "lab_threshold": 5.7,
    }
    assert api_request("POST", "/api/v1/cohorts/query", lab_filter).json()["count"] == 13
    combined_filter = {"diagnosis_code": "44054006", "drug_code": "860975", **lab_filter}
    assert api_request("POST", "/api/v1/cohorts/query", combined_filter).json()["count"] == 13

    nine_db = tmp_path / "nine.sqlite3"
    shutil.copyfile(db, nine_db)
    with sqlite3.connect(nine_db) as con:
        for source_id in ("p2", "p3"):
            remove_key = patient_key(source_id, b"x" * 32)
            for table in ("conditions", "medications", "observations", "patients"):
                con.execute(f"DELETE FROM {table} WHERE patient_key=?", (remove_key,))
    api_module.DB_PATH = nine_db
    suppressed = api_request("GET", "/api/v1/research/canonical").json()
    assert suppressed["status"] == "SUPPRESSED"
    assert "count" not in suppressed


def test_pseudonym_key_is_stable_and_scoped() -> None:

    assert patient_key("generated-id", b"a" * 32) == patient_key("generated-id", b"a" * 32)
    assert patient_key("generated-id", b"a" * 32) != patient_key("generated-id", b"b" * 32)


def test_pseudonym_collision_is_recorded_safely(tmp_path: Path, monkeypatch) -> None:
    from clinicalvault.ingestion import pipeline

    source = tmp_path / "collision"
    source.mkdir()
    write_csv(
        source / "patients.csv",
        ["Id", "BIRTHDATE"],
        [["generated-a", "1980-01-01"], ["generated-b", "1981-01-01"]],
    )
    write_csv(source / "conditions.csv", ["PATIENT", "CODE"], [])
    write_csv(source / "medications.csv", ["PATIENT", "CODE", "DESCRIPTION", "START"], [])
    write_csv(source / "observations.csv", ["PATIENT", "CODE", "DATE", "VALUE", "UNITS"], [])
    monkeypatch.setattr(pipeline, "patient_key", lambda _source, _secret: "same-key")
    db = tmp_path / "collision.sqlite3"
    pipeline.ingest(source, db, b"c" * 32)
    with sqlite3.connect(db) as con:
        reasons = [
            row[0]
            for row in con.execute(
                "SELECT reason_code FROM row_dispositions WHERE source_file='patients.csv' ORDER BY row_number"
            )
        ]
    assert reasons == ["ACCEPTED", "PSEUDONYM_COLLISION"]


def test_secret_length_and_written_date_preservation(tmp_path: Path) -> None:
    from clinicalvault.ingestion.pipeline import InputError, calendar_date

    assert calendar_date("2020-04-10T23:59:00-09:00") == "2020-04-10"
    try:
        ingest(tmp_path, tmp_path / "x.db", b"short")
    except InputError as error:
        assert str(error) == "PSEUDONYM_KEY_TOO_SHORT"
    else:
        raise AssertionError("short key accepted")


def test_malformed_header_rolls_back_run(tmp_path: Path) -> None:
    source = fixture_dir(tmp_path / "malformed")
    (source / "patients.csv").write_text("")
    db = tmp_path / "bad.sqlite3"
    from clinicalvault.ingestion.pipeline import InputError

    try:
        ingest(source, db, b"z" * 32)
    except InputError as error:
        assert str(error) == "MALFORMED_HEADER"
    else:
        raise AssertionError("empty header accepted")
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM ingestion_runs").fetchone()[0] == 0
