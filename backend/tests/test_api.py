from clinicalvault.api import app as api_module


def test_api_health_and_missing_dataset(tmp_path, api_request):
    api_module.DB_PATH = tmp_path / "missing.sqlite3"
    assert api_request("GET", "/health").json() == {"status": "ok"}
    assert api_request("GET", "/").status_code == 200
    assert api_request("GET", "/static/app.js").status_code == 200
    assert api_request("GET", "/static/styles.css").status_code == 200
    response = api_request("GET", "/api/v1/research/canonical")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "DATA_NOT_INGESTED"


def test_query_dsl_rejects_individual_target(tmp_path, api_request):
    api_module.DB_PATH = tmp_path / "missing.sqlite3"
    response = api_request(
        "POST",
        "/api/v1/cohorts/query",
        payload={
            "diagnosis_code": "44054006",
            "lab_code": "4548-4",
            "operator": "gt",
            "threshold": 5.7,
            "drug": "metformin",
            "patient_id": "demo-1",
        },
    )
    assert response.status_code == 422
    assert "demo-1" not in response.text


def test_catalog_is_finite_and_has_no_patient_counts(api_request):
    response = api_request("GET", "/api/v1/catalog")
    assert response.status_code == 200
    catalog = response.json()
    assert "44054006" in catalog["diagnoses"]
    assert "860975" in catalog["medications"]
    assert catalog["labs"]["4548-4"]["units"] == ["%"]
    assert set(catalog) == {"diagnoses", "medications", "labs"}


def test_unsupported_catalog_code_and_unit_are_refused(tmp_path, api_request):
    api_module.DB_PATH = tmp_path / "missing.sqlite3"
    unknown_code = api_request("POST", "/api/v1/cohorts/query", {"diagnosis_code": "99999999"})
    assert unknown_code.status_code == 422
    unknown_unit = api_request(
        "POST",
        "/api/v1/cohorts/query",
        payload={
            "lab_code": "33914-3",
            "lab_unit": "mL/min",
            "lab_operator": "gt",
            "lab_threshold": 90,
        },
    )
    assert unknown_unit.status_code == 422
