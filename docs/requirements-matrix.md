# Requirements and verification matrix

| Requirement | State | Evidence / remaining gap |
|---|---|---|
| Distinct-patient canonical cohort | Implemented and full-data verified | SQL returned 66 and matched independent streaming reference logic |
| Exact calendar birthday | Implemented | Unit tests cover exact 18th birthday behavior |
| Strict later-day HbA1c > 5.7% | Implemented and full-data verified | API/integration tests and independent full-data cross-check |
| Four CSV inputs and private store | Implemented and full-data verified | All prescribed headers and row totals reconcile; source IDs absent from normalized store |
| Reconciliation and safe rejection reasons | Implemented and full-data verified | Every input row has an accepted, rejected, or duplicate disposition; no raw rejected values stored |
| Stable HMAC pseudonyms | Implemented and full-data verified | Key and manifest checks; owner-only DB; privacy audit found no direct-ID exact matches |
| Under-10 suppression | Implemented | API and browser tests cover suppressed and releasable cohorts |
| Safe aggregate query builder | Implemented | Catalog-allowlisted diagnosis, drug, and lab filters; parameterized SQL and comparator validation |
| Privacy-aware responsive frontend | Implemented and browser-tested | Playwright checks desktop/mobile, keyboard, theme contrast, reduced motion, query builder, and suppression |
| Bad-input demonstration | Implemented | Synthetic orphan, invalid date, unsupported unit; safe reason codes only |
| Dependency lock and audits | Implemented and locally verified | `uv.lock`, pip-audit, dependency license check, repository secret/data scan |
| Docker / clean-stack E2E | Locally verified with synthetic fixture | Local image built, container ingested generated data, health endpoint passed, and canonical result returned 11; hosted Actions remains pending |
| GitHub repository, branches, PRs, CI | Implemented and verified | Public repository published; CI PR #1 merged; push, PR, and post-merge `main` Actions runs passed |
