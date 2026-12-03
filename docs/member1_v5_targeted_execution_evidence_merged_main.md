# Member 1 — V5 Targeted A01–A05 Actual Windows Acceptance Evidence

Run UTC: 2026-12-02T23:08:50.284493+00:00
Python: 3.11.9
Baseline branch/PR: feature/member1-files / PR #6 (verify git remotely).
This is independent local test evidence, not approval from Member 6.

## Pinned ROR preservation

- SHA256 before: `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`
- SHA256 after: `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`
- Egyptian organizations: 293
- Provisional accepted candidates: 72
- Round21 statuses retained: excluded 219; needs_review 2; unmatched outside ROR 1.
- Isolated stage (not committed): `C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage`

## Actual commands, exit statuses and outputs

### Targeted five-finding regressions

Command: `python -B -m pytest -q -p no:cacheprovider tests/test_member1_v5_targeted.py`
Exit code: `0`

```text
.....................................                                    [100%]
37 passed in 8.87s

```

### Full combined suite

Command: `python -B -m pytest -q -p no:cacheprovider`
Exit code: `0`

```text
........................................................................ [ 15%]
.................................................................s...... [ 30%]
.......................................s................................ [ 45%]
..........................................................s............. [ 60%]
..........s............................................................. [ 75%]
........................................................................ [ 90%]
.............................................                            [100%]
473 passed, 4 skipped in 27.16s

```

### Dependencies

Command: `python -B -m pip check`
Exit code: `0`

```text
No broken requirements found.

```

### ROR snapshot_check

Command: `python -B -m scripts.member1.snapshot_check`
Exit code: `0`

```text
=== ROR RAW SNAPSHOT ===
File: data\raw\ror\v2.16-2026-11-19-ror-data.zip
SHA256: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
ZIP members: ['v2.16-2026-11-19-ror-data.json', 'v2.16-2026-11-19-ror-data.csv']
Snapshot integrity: PASSED
No files modified

```

### ROR extraction_check

Command: `python -B -m scripts.member1.extraction_check`
Exit code: `0`

```text
=== ROR EXTRACTION REPRODUCIBILITY ===
Rows: 293
Columns: 10
All values compared after sorting by ROR ID: PASSED
No files modified

```

### ROR profile_check

Command: `python -B -m scripts.member1.profile_check`
Exit code: `0`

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

### ROR university_review_check

Command: `python -B -m scripts.member1.university_review_check`
Exit code: `0`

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

### Fresh isolated regeneration

Command: `python -B -m scripts.member1.regenerate_v5 --staging-dir C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage`
Exit code: `0`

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
Staging: C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage

```

### Repeat-run verification

Command: `python -B -m scripts.member1.regenerate_v5 --staging-dir C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage --verify-existing`
Exit code: `0`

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
Staging: C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage

```

### Verified staged report

Command: `python -B -m scripts.member1.quality_report_generate_verified --interim C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\ror_egyptian_organizations.csv --universities C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\ror_universities.csv --output C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\verified.md`
Exit code: `0`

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
Created: C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\verified.md
Manifest checks: 11
Verified candidate counts appear in the generated report
Source datasets unchanged.
VERIFIED REPORT GENERATION: PASSED

```

### Optimized full-schema verified report

Command: `python -B -O -m scripts.member1.quality_report_generate_verified --interim C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\ror_egyptian_organizations.csv --universities C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\ror_universities.csv --output C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\verified_optimized.md`
Exit code: `0`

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
Created: C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\verified_optimized.md
Manifest checks: 11
Verified candidate counts appear in the generated report
Source datasets unchanged.
VERIFIED REPORT GENERATION: PASSED

```

### Real ROR profile

Command: `python -B -m scripts.member1.reusable_profile --input data/interim/ror_egyptian_organizations.csv --label ROR --stage before --provenance real --keys ror_id --json-cols aliases acronyms organization_type relationships --output-dir C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\ror_profile`
Exit code: `0`

```text
V5 REUSABLE PROFILE: PASSED 293 rows real

```

### Isolated synthetic comparison

Command: `python -B -m scripts.member1.reusable_profile --input tests/fixtures/member1_v5/synthetic_openalex_before.csv --after tests/fixtures/member1_v5/synthetic_openalex_after.csv --label synthetic_OpenAlex --stage synthetic_before --provenance synthetic --official-reports-dir C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\research-output-of-egyptian-universities\reports --keys work_id --numeric citation_count --dates publication_date --json-cols authorships --output-dir C:\Users\ABOBAKER\Desktop\wrangling project\phase 1\Member1_Phase1_Final_Merged_Stage\synthetic_profile`
Exit code: `0`

```text
V5 REUSABLE PROFILE: PASSED 3 rows synthetic

```
