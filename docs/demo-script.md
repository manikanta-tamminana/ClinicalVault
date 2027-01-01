# Three-minute demo script

1. Explain that the source is synthetic, the repository excludes the challenge CSVs, and show the deterministic generated fixture.
2. Run `make setup`, `make test`, then `make demo`.
3. Set a disposable local HMAC key and run the CLI ingestion command.
4. Run `make bad-input-demo` with a disposable key. Point out the orphan, invalid date, and unsupported HbA1c unit and their safe reason counts.
5. Start the API on loopback and open the dashboard or `/docs`. Run the canonical query.
6. Explain earliest metformin date, exact birthday, diagnosis-any-date, strictly later calendar day, distinct count, and suppression behavior.
7. Explain that full-data ingestion reconciles every row and the independent cohort check matches. Show the aggregate-only result of 66, clearly labeling it synthetic data. Browser and Docker verification use generated fixtures.
