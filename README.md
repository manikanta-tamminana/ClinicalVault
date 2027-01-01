# ClinicalVault

ClinicalVault is a local-first portfolio implementation of the Dumroo Hackathon 3 clinical cohort challenge. It ingests the four synthetic Coherent Data Set CSVs, pseudonymizes patient keys, validates and reconciles rows, and serves aggregate cohort results through a local API and responsive dashboard. It makes no claim of hackathon submission or award.

> **Data boundary** The challenge dataset is synthetic. Source CSVs, populated databases, credentials, and patient-level artifacts are excluded from Git. The Coherent Data Set is distributed by MITRE under CC BY 4.0. See [attribution](docs/attribution.md). Full-data validation used files kept in the operator's Downloads folder. The repository contains no source data or populated database.

![ClinicalVault desktop dashboard](docs/screenshots/dashboard-desktop.png)

## Quick start

Requires Python 3.12+ and `uv`.

```sh
make setup
make test
make lint
make format-check
make demo
export CLINICALVAULT_HMAC_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
PYTHONPATH=backend uv run --locked python -m clinicalvault.cli ingest-data --data-dir demo-fixture --database clinicalvault.sqlite3
CLINICALVAULT_DB=clinicalvault.sqlite3 PYTHONPATH=backend uv run --locked uvicorn clinicalvault.api.app:app
```

Open `http://127.0.0.1:8000/` for the dashboard or `/docs` for OpenAPI. The deterministic fixture is synthetic and contains 11 generated patients. `make bad-input-demo` shows safe reasons for a synthetic orphan patient, invalid date, and unsupported HbA1c unit. For the full challenge data, pass the folder containing exactly `patients.csv`, `conditions.csv`, `medications.csv`, and `observations.csv`. Keep the database and key private and bind only to loopback.

## Research definition

Distinct patients must be at least 18 on their earliest metformin start date, have SNOMED `44054006` at any date, and have an LOINC `4548-4` result in percent strictly above 5.7 on a later calendar day. Dates use the source's written `YYYY-MM-DD` component without timezone conversion. Counts below 10 receive a generic suppression response.

## Verified full-data result

All four supplied files were profiled and ingested locally. Source rows reconcile exactly to accepted, rejected, and duplicate dispositions. The canonical query returned **66 distinct patients**, and an independent streaming reference implementation returned the same answer. This is a synthetic dataset result and is not a clinical finding. Details, exclusions, and performance context are in [full-data validation](docs/data-validation.md).

## Architecture and privacy

```mermaid
flowchart LR
  A[Four local CSVs] --> B[Streaming row validation]
  B --> C[HMAC pseudonymization]
  C --> D[(Local SQLite store)]
  B --> E[Safe row disposition codes]
  D --> F[Parameterized aggregate query]
  F --> G[Threshold policy]
  G --> H[Aggregate-only FastAPI and dashboard]
```

The pipeline uses namespace-scoped HMAC-SHA-256 keys, a dataset manifest, explicit row dispositions, parameterized SQL, and an allowlisted cohort query builder. It stores no source patient ID in normalized tables or row disposition records. A pseudonym remains linkable and sensitive. The local database and key must be protected and deleted together. This prototype has no authentication, multi-user authorization, query budget, or formal differential privacy guarantee. Thresholding alone does not prevent query composition or differencing. Read the [threat model](docs/threat-model.md).

The query builder supports only catalog-validated diagnosis, medication, and lab filters, a known comparator set, and normalized units. It does not accept SQL or free-form source values. API authentication is not implemented, so keep the service on loopback.

## Verification

```sh
make test
make lint
make format-check
make audit
make licenses
```

The suite includes unit, API, integration, and real-browser Playwright checks using generated fixtures. CI also builds and smoke-tests a Docker image with generated data. `uv.lock` pins the resolved dependency graph. Current local verification and full-data row accounting are summarized in [testing status](docs/testing.md) and [requirements matrix](docs/requirements-matrix.md).

## Repository and attribution

Source repository: [github.com/manikanta-tamminana/ClinicalVault](https://github.com/manikanta-tamminana/ClinicalVault). The default branch is protected by CI checks for the locked test suite, audits, and a synthetic-data Docker smoke test.

The dataset attribution is documented in [docs/attribution.md](docs/attribution.md). Project code is MIT licensed in [LICENSE](LICENSE). The source dataset is synthetic and is not included in this repository.
