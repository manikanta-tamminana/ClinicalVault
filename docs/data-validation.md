# Full-data validation

## Scope and handling

Validation used the four challenge CSVs in the local Downloads folder. The files and the resulting SQLite database were never copied into the repository. Results below are aggregate counts only. This source is synthetic and results are not clinical findings.

## Input reconciliation

| File | Input rows | Accepted | Rejected | Duplicates |
|---|---:|---:|---:|---:|
| patients.csv | 3,539 | 3,539 | 0 | 0 |
| conditions.csv | 35,874 | 35,874 | 0 | 0 |
| medications.csv | 371,210 | 371,074 | 70 | 66 |
| observations.csv | 1,480,409 | 1,464,480 | 14,640 | 1,289 |

Every source row reconciles to one disposition. Medication rejections were invalid date relationships. Observation rejections were incompatible units. Repeated normalized events were recorded as duplicates. The independent privacy check found zero foreign-key violations, zero direct-identifier exact matches in normalized storage, and owner-only database permissions.

## Source mappings

The source profile contained 155 observation codes and 160 code/unit pairs. HbA1c code `4548-4` used `%` throughout the supplied file. Equivalent mass concentration and enzyme activity units have explicit conversions. The two eGFR units `mL/min/{1.73_m2}` and `mL/min` are not treated as interchangeable, so the latter is quarantined. Metformin source code `860975` is RxNorm-mapped to metformin. Non-numeric observations remain categorical text and are not coerced into numeric lab values.

## Cohort cross-check

The production canonical SQL returned 66 distinct patients. A separate streaming reference calculation over the CSV files returned 66, with `reference_cross_check=MATCH`. The release threshold is 10. The reference verifies age on earliest medication start, diagnosis presence, numeric HbA1c in percent, strict later calendar day, and distinct patient count.

## Performance context

A local warm-query check on the approximately 995 MB SQLite database measured eight canonical-query runs. Median was about 291 ms, with observed range about 268–312 ms. The query plan used medication, condition, and observation indexes and a temporary B-tree for distinct counting. These timings are one local synthetic-data measurement, not a deployment guarantee.
