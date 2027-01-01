# Testing status

## Local checks

The locked environment was synchronized from `uv.lock`. Verification includes:

- `uv run --locked pytest -q` for unit, API, integration, and Playwright browser tests.
- Ruff lint and format checks.
- Python compilation and JavaScript syntax checks.
- `pip-audit` vulnerability scan and the project license audit script.
- Full-data reconciliation, privacy checks, and an independent cohort reference calculation.

The latest suite run before final repository cleanup passed 14 tests. The browser suite starts a local API against generated fixture data and checks desktop/mobile behavior, keyboard interaction, theme contrast, reduced motion, query-builder behavior, and suppression. Screenshots in `docs/screenshots/` use generated fixture data.

## Full-data checks

Full-data totals, disposition reconciliation, privacy checks, independent result comparison, and query timing are recorded in [data-validation.md](data-validation.md). The canonical query returned 66 and matched the independent reference. The input dataset remains outside Git.

## Security and licensing

`pip-audit` reported no known vulnerabilities in the locked Python environment. The dependency license audit found no unresolved package licenses. A repository scan checks tracked and untracked non-ignored files for likely secrets and prohibited data/database assets. These automated checks are useful signals and do not replace expert review.

## Docker and CI

The GitHub Actions workflow is configured to install locked dependencies and Chromium, run tests and audits, and build and smoke-test the Docker workflow with only generated fixture data. A local Docker image build and generated-data smoke test passed. The CI workflow passed on the PR, branch push, and merged `main` commit. It runs locked tests, audits, and the synthetic-data Docker smoke test. The workflow emits a non-blocking Node.js 20 deprecation annotation from the pinned third-party action versions.
