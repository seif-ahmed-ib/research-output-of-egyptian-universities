# Member 1 V5 — Actual local execution evidence

Generated UTC: 2026-12-01T16:36:41.452923+00:00
Baseline: main 7fe1b76 merged into Member 1 at 9ec3ee0 (verify current Git history separately).

## Immutable ROR snapshot

- SHA256 before: `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`
- SHA256 after: `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`
- Egyptian organizations: 293
- Accepted provisional candidates: 72
- Excluded: 219
- Pending entity-specific review: 2
- Hurghada remains unmatched outside ROR dataset; do not fabricate ROR ID.

## Offline outputs (local only; not final team reports)

- Isolated stage: `reports/member1_v5_local_staging`
- Real ROR machine-readable profile: `reports/member1_v5_local_staging/ror_profile/profile.json`
- Synthetic same-source comparison: `reports/member1_v5_local_staging/synthetic_profile/profile.json`
- Verified staged report: `reports/member1_v5_local_staging/verified_quality.md`
- Real downstream OpenAlex/Crossref/Wikipedia and cleaning results not claimed.

## Checks and terminal evidence

### Full combined tests

```text
........................................................................ [ 28%]
........................................................................ [ 57%]
........................................................................ [ 86%]
...................................                                      [100%]
251 passed in 31.66s
```

### Dependencies

```text
No broken requirements found.
```

### snapshot_check

```text
=== ROR RAW SNAPSHOT ===
File: data\raw\ror\v2.16-2026-11-19-ror-data.zip
SHA256: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
ZIP members: ['v2.16-2026-11-19-ror-data.json', 'v2.16-2026-11-19-ror-data.csv']
Snapshot integrity: PASSED
No files modified
```

### extraction_check

```text
=== ROR EXTRACTION REPRODUCIBILITY ===
Rows: 293
Columns: 10
All values compared after sorting by ROR ID: PASSED
No files modified
```

### profile_check

```text
=== ROR DATA QUALITY PROFILE ===
Dataset structure: {'row_count': 293, 'column_count': 10, 'duplicate_rows': 0, 'missing_key_count': 0, 'duplicate_key_count': 0}

Missingness (including former_names):
            column  total_rows  missing_count  missing_pct  unique_non_null
           ror_id         293              0         0.00              293
          name_ar         293            137        46.76              156
          name_en         293             33        11.26              260
          aliases         293              0         0.00              109
         acronyms         293              0         0.00              167
     former_names         293            293       100.00                0
     country_code         293              0         0.00                1
organization_type         293              0         0.00               16
    relationships         293              0         0.00               52
          raw_ref         293              0         0.00              293

Nested JSON arrays:
            column  missing  empty_array  nonempty_array  invalid_json_array
          aliases        0          185             108                   0
         acronyms        0          125             168                   0
organization_type        0            0             293                   0
    relationships        0          238              55                   0

Organization type counts (overlap allowed):
 education     126
funder         57
facility       33
nonprofit      32
government     32
company        28
healthcare     22
other          14
archive         6

Invalid ROR ID formats: 0
Missing both preferred name columns: 26
Invalid raw refs: 0
Mismatched source IDs: 0

Structural checks: PASSED; missing names are not fabricated
No files modified
```

### university_review_check

```text
=== UNIVERSITY REVIEW AUDIT ===
All organizations: 293
Review status counts:
 review_status
excluded        219
accepted         72
needs_review      2
Accepted university list agrees with source data: PASSED
Entity-specific reviews remain documented in the review CSV
No files modified
```

### Fresh offline regeneration

```text
=== UNIVERSITY REVIEW AUDIT ===
All organizations: 293
Review status counts:
 review_status
excluded        219
accepted         72
needs_review      2
Accepted university list agrees with source data: PASSED
Entity-specific reviews remain documented in the review CSV
No files modified
V5 OFFLINE REGENERATION: PASSED
Mode: create
Raw SHA256 before/after: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
Egyptian ROR rows: 293
Staged universities: 72
Staging: reports\member1_v5_local_staging
```

### Safe repeat-run

```text
=== UNIVERSITY REVIEW AUDIT ===
All organizations: 293
Review status counts:
 review_status
excluded        219
accepted         72
needs_review      2
Accepted university list agrees with source data: PASSED
Entity-specific reviews remain documented in the review CSV
No files modified
V5 OFFLINE REGENERATION: PASSED
Mode: verify-existing
Raw SHA256 before/after: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
Egyptian ROR rows: 293
Staged universities: 72
Staging: reports\member1_v5_local_staging
```

### Staged verified report

```text
=== UNIVERSITY REVIEW AUDIT ===
All organizations: 293
Review status counts:
 review_status
excluded        219
accepted         72
needs_review      2
Accepted university list agrees with source data: PASSED
Entity-specific reviews remain documented in the review CSV
No files modified
=== VERIFIED QUALITY REPORT ===
Created: reports\member1_v5_local_staging\verified_quality.md
Manifest checks: 11
Verified candidate counts appear in the generated report
Source datasets unchanged.
VERIFIED REPORT GENERATION: PASSED
```

### Real ROR profiler

```text
V5 REUSABLE PROFILE: PASSED 293 rows real
```

### Synthetic before/after profiler

```text
V5 REUSABLE PROFILE: PASSED 3 rows synthetic
```
