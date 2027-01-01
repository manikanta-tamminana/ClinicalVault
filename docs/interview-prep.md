# Interview preparation

## Explain the main query

First compute the minimum normalized metformin start date per pseudonymous patient. Compare birth date against that date using month and day for exact age. Require a type 2 diabetes code at any date. Use `EXISTS` for an HbA1c value over 5.7% with a percent unit and a strictly later calendar date. Count distinct patient keys to avoid repeated-event multiplication.

## Likely questions

- Why use HMAC rather than a random key? Stable cross-table linkage is needed. HMAC keeps the identifier deterministic within a secret-key environment. The key still makes the pseudonym sensitive.
- Why use `EXISTS`? Conditions and observations can repeat. An existence test avoids join fan-out and duplicate patient counts.
- Why preserve source calendar date? Timezone conversion can move a timestamp to another date and alter strict same-day eligibility.
- Why is a threshold of 10 insufficient? Two overlapping safe-looking aggregates can be differenced to infer a small group. Broader query access needs composition controls and governance.
- Why local SQLite? It makes the initial demo easy to run without a service. Its role model is limited, so multi-user production use needs a PostgreSQL migration and a read-only database role.
- What remains to validate? Actual source headers, supported unit variants, medication mappings, performance, and all full-data answers because the supplied archive was not present.

## Add a query safely

Specify a finite typed query model and allowlisted code/unit/operator values. Compile only parameterized SQL. Reject patient-level identifiers. Apply suppression before any response, error, history, chart, or export is produced. Add unit, integration, API, and overlap-disclosure tests before exposing a new shape.
