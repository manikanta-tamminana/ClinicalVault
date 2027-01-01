# Decision 0001: local SQLite vertical slice

SQLite provides a reproducible zero-service local demo and transactional ingestion while the prescribed dataset is unavailable. The long-term brief proposes PostgreSQL, Alembic, and separate schemas. SQLite does not provide equivalent role separation, so the current API opens the file read-only and is intended for loopback local use only. Migrate to PostgreSQL before multi-user use.
