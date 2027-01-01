"""Aggregate-only API with suppression applied before serialization."""

from __future__ import annotations

import json
import math
import os
import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from clinicalvault.domain.cohort import aggregate_count, qualifying_count, released_count

app = FastAPI(
    title="ClinicalVault", version="0.1.0", description="Local aggregate clinical cohort API"
)
PROJECT_PATH = Path(__file__).resolve().parents[3]
FRONTEND_PATH = PROJECT_PATH / "frontend"
CATALOG = json.loads((PROJECT_PATH / "configs" / "catalog.json").read_text(encoding="utf-8"))
app.mount("/static", StaticFiles(directory=FRONTEND_PATH), name="static")
DB_PATH = Path(os.getenv("CLINICALVAULT_DB", "clinicalvault.sqlite3"))


@app.exception_handler(RequestValidationError)
async def safe_validation_error(_request: object, _exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "code": "INVALID_REQUEST",
                "message": "Request did not match the supported cohort query.",
            }
        },
    )


class CohortRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    diagnosis_code: str | None = Field(default=None, pattern=r"^\d{1,18}$", max_length=18)
    drug_code: str | None = Field(default=None, pattern=r"^\d{1,18}$", max_length=18)
    lab_code: str | None = Field(default=None, pattern=r"^[A-Za-z0-9.-]{1,40}$", max_length=40)
    lab_unit: str | None = Field(default=None, max_length=40)
    lab_operator: Literal["gt", "gte", "lt", "lte", "eq"] | None = None
    lab_threshold: float | None = Field(default=None, ge=-1_000_000, le=1_000_000)

    @model_validator(mode="after")
    def validate_query_shape(self) -> CohortRequest:
        if not any((self.diagnosis_code, self.drug_code, self.lab_code)):
            raise ValueError("At least one filter is required.")
        lab_fields = (self.lab_unit, self.lab_operator, self.lab_threshold)
        if self.lab_code is not None and any(value is None for value in lab_fields):
            raise ValueError("A lab query requires unit, comparator, and threshold.")
        if self.lab_code is None and any(value is not None for value in lab_fields):
            raise ValueError("Lab parameters require a lab code.")
        if self.lab_threshold is not None and not math.isfinite(self.lab_threshold):
            raise ValueError("Lab threshold must be finite.")
        return self


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_PATH / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/catalog")
def catalog() -> dict[str, object]:
    """Return source-profiled code names and canonical units without patient counts."""
    return CATALOG


@app.get("/api/v1/research/canonical")
def canonical() -> dict[str, object]:
    if not DB_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail={"code": "DATA_NOT_INGESTED", "message": "No local dataset is available."},
        )
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as connection:
        return released_count(qualifying_count(connection))


@app.post("/api/v1/cohorts/query")
def query(request: CohortRequest) -> dict[str, object]:
    if request.diagnosis_code is not None and request.diagnosis_code not in CATALOG["diagnoses"]:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "UNSUPPORTED_QUERY",
                "message": "Diagnosis code is not in the allowed catalog.",
            },
        )
    if request.drug_code is not None and request.drug_code not in CATALOG["medications"]:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "UNSUPPORTED_QUERY",
                "message": "Medication code is not in the allowed catalog.",
            },
        )
    if request.lab_code is not None:
        lab = CATALOG["labs"].get(request.lab_code)
        if lab is None or not lab["numeric_comparable"] or request.lab_unit not in lab["units"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "UNSUPPORTED_QUERY",
                    "message": "Lab code or unit is not in the allowed catalog.",
                },
            )
    if not DB_PATH.is_file():
        raise HTTPException(
            status_code=503,
            detail={"code": "DATA_NOT_INGESTED", "message": "No local dataset is available."},
        )
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as connection:
        count = aggregate_count(
            connection,
            diagnosis_code=request.diagnosis_code,
            drug_code=request.drug_code,
            lab_code=request.lab_code,
            lab_unit=request.lab_unit,
            lab_operator=request.lab_operator,
            lab_threshold=request.lab_threshold,
        )
    return released_count(count)
