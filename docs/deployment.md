# Local deployment

No hosted deployment is configured. Install Python 3.12 and `uv`, run `make setup`, set a local secret `CLINICALVAULT_HMAC_KEY` with at least 32 characters, then use `make ingest DATA_DIR=/local/path`. Run the API with `CLINICALVAULT_DB=/local/path/clinicalvault.sqlite3 uv run uvicorn clinicalvault.api.app:app --app-dir backend --host 127.0.0.1`. Keep the database and secret on an encrypted, access-controlled device. No cloud costs are incurred by this workflow.


## Docker Compose

With Docker available, set `DATA_DIR` to the folder containing the four local CSVs and set `CLINICALVAULT_HMAC_KEY` in the shell. Run `docker compose up --build`. Compose mounts the source folder read-only and binds the service to loopback. The database is stored in a named local volume. The dataset is not copied into the image. Stop with `docker compose down`. Removing the named volume deletes the local DB and its run data. The Compose flow has not been executed in this workspace because Docker daemon access was denied.
