# Threat model and disclosure limits

## Assets and trust boundaries

Source CSVs contain direct identifiers and remain on the operator's machine. The HMAC key and local SQLite file are sensitive assets. The API is intended to bind to loopback. The Python process, OS account, and local filesystem are trusted in this prototype. The repository and future GitHub contents are public.

## Controls implemented

- Patient source IDs are transformed with an HMAC-SHA-256 key and domain prefix. The full source ID is not stored in normalized tables or rejection records.
- The local database is created with owner-only permissions on POSIX systems. The API opens it read-only.
- CSV field validation, parameterized SQL, narrow Pydantic request contracts, generic validation errors, and an aggregate-only response surface reduce accidental exposure.
- Cohort counts below 10 share one generic response. There is no patient lookup or export endpoint.

## Risks remaining

The HMAC pseudonym enables linkage and remains sensitive. Key compromise enables re-identification if source IDs are known. Birth dates and clinical data are retained locally. A compromised local account can inspect the database. There is no authentication, multi-user authorization, rate limiting, or formal privacy budget. Count thresholding alone does not stop differencing, overlapping-query composition, repeated release comparisons, membership inference, or temporal inference. The current one-query surface reduces query flexibility but does not establish a formal privacy guarantee.

Before enabling multiple analysts or query shapes, define cohort overlap restrictions, query history and budgets, governance, and either carefully composed differential privacy or another justified disclosure-control mechanism. Do not claim that rate limits or threshold 10 alone prevent re-identification. A keyed environment check and source manifest prevent mixing datasets or rotating keys inside an existing store. Key rotation requires a fresh database and complete re-ingestion with a new key. Delete the DB and key together when retiring an environment.
