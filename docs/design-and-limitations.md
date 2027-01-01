# Design, limitations, and AI-use summary

ClinicalVault uses streaming CSV ingestion, namespace-scoped HMAC patient pseudonyms, transactional local storage, parameterized aggregate SQL, and a common suppression policy. The canonical cohort result counts distinct patients meeting age, diagnosis, medication, and later-day HbA1c criteria. A finite catalog-validated query builder and responsive dashboard use the same aggregate API.

The implementation uses SQLite for a local single-process workflow. It has no authentication, multi-user authorization, formal query budget, or formal differential privacy guarantee. Threshold 10 alone does not prevent composition or differencing. It is intended for local use and is not a hardened clinical service. Source-specific mapping policy, full-data results, and local performance are detailed in [data validation](data-validation.md). The input dataset is synthetic and is not included in the repository.

AI assistance was used to inspect the challenge specification, implement the pipeline/API/UI, author tests and documentation, profile source code/unit catalogs, and run audits. Verification caught and corrected streaming checksum reads, generic validation errors, an incorrect frontend API origin, and query-builder test expectations. The full-data canonical result was independently cross-checked. The local vulnerability and license audits passed. Docker daemon execution and hosted GitHub Actions have not yet been verified.

One exploratory source-profiling command accidentally emitted observation value examples into a tool output, including an encoded value. It did not emit patient IDs or write those values to repository files. The output was unnecessary. Follow-up source profiling and validation used aggregate-only summaries, and repository scans are configured to detect accidental data assets. This incident is recorded here to make the development process transparent.

Remaining uncertainty includes portability to source variants, security under multi-user deployment, and performance outside the measured local environment. No regulatory compliance claim is made.
