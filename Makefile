.PHONY: setup test lint format-check audit licenses browser-test demo api ingest docker-demo bad-input-demo
setup:
	uv sync --locked --no-install-project --extra dev

test:
	uv run --locked pytest -q

lint:
	uv run --locked ruff check backend

format-check:
	uv run --locked ruff format --check backend

audit:
	uv run --locked pip-audit --progress-spinner off

licenses:
	uv run --locked python scripts/audit_licenses.py

browser-test:
	uv run --locked playwright install chromium
	uv run --locked pytest -q backend/tests/e2e

# Creates only non-identifying deterministic generated fixture data.
demo:
	PYTHONPATH=backend uv run python -m clinicalvault.cli create-demo --output demo-fixture

api:
	PYTHONPATH=backend uv run uvicorn clinicalvault.api.app:app --reload

ingest:
	@test -n "$(DATA_DIR)" || (echo 'Set DATA_DIR=/path/to/coherent-clinical-data-csv' && exit 2)
	PYTHONPATH=backend uv run python -m clinicalvault.cli ingest-data --data-dir "$(DATA_DIR)"

docker-demo:
	@test -n "$(DATA_DIR)" || (echo 'Set DATA_DIR=/path/to/coherent-clinical-data-csv' && exit 2)
	docker compose up --build

bad-input-demo:
	@test -n "$(CLINICALVAULT_HMAC_KEY)" || (echo 'Set CLINICALVAULT_HMAC_KEY to a disposable secret' && exit 2)
	PYTHONPATH=backend uv run python -m clinicalvault.cli create-demo --output /tmp/clinicalvault-bad-fixture --include-bad-inputs
	PYTHONPATH=backend uv run python -m clinicalvault.cli ingest-data --data-dir /tmp/clinicalvault-bad-fixture --database clinicalvault-bad-demo.sqlite3
