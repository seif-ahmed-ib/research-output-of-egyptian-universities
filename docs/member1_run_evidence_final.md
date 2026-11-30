# Member 1 — Verified execution evidence (Phase 1)

> **CURRENT HANDOFF — ROUND 21 (2026-11-30):** 293 Egyptian ROR organizations; 72 accepted university candidates, 219 excluded, 2 institution-specific reviews and 1 separately documented unmatched university. The older figures below remain historical evidence. For the latest execution evidence, see `docs/member1_current_handoff_index.md`.

This is a **curated record of outputs supplied in `Windows PowerShell 5.docx` and in the conversation**, not the complete PowerShell transcript. It captures successful runs and omits exploratory failures. Nothing here claims a new execution on the recipient's computer.

## 1. ROR source download / integrity

```text
ROR version: v2.16
Snapshot publication date: 2026-11-19
Zenodo record: 24378467
ZIP: v2.16-2026-11-19-ror-data.zip
MD5 verified: True
SHA256: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
ZIP contains JSON and CSV
```

Source ingestion was performed on the owner's Windows machine. The offline verification command is:

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.snapshot_check
```

## 2. Egyptian organizations baseline

```text
All ROR records in global snapshot: 152297
Egyptian organizations: 293
Interim columns: 10
Duplicate ROR IDs: 0
Missing ROR IDs: 0
Non-EG country codes in interim export: 0
```

## 3. Rebuild from raw, no overwrite

```text
=== REAL ROR CSV EXPORT TEST ===
Source SHA256: PASSED
Exported rows: 293
Columns: 10
Existing CSV comparison: PASSED
All rows and values match.
Temporary test directory cleaned.
Original files unchanged.
=== REAL EXPORT TEST: PASSED ===
```

## 4. Structure and missingness

```text
=== REAL ROR STRUCTURE PROFILING ===
row_count: 293
column_count: 10
duplicate_rows: 0
missing_key_count: 0
duplicate_key_count: 0
Dataset dimensions: PASSED
Duplicate calculations: PASSED
Missing key calculations: PASSED
Egypt country filter: PASSED
```

```text
Column                 missing_count   missing_pct
ror_id                            0           0.00
name_ar                         137          46.76
name_en                          33          11.26
aliases                           0           0.00
acronyms                          0           0.00
former_names                    293         100.00
country_code                      0           0.00
organization_type                 0           0.00
relationships                     0           0.00
raw_ref                           0           0.00
```

`former_names` is not mapped to separate values in current extraction. Empty JSON arrays are non-null. No numeric or datetime ranges apply to the current string-typed interim columns.

## 5. Invalid values, nested JSON and type distributions

```text
Invalid ROR ID formats: 0
Invalid raw references: 0
Mismatched source IDs: 0
Invalid JSON arrays: 0
Missing both preferred names: 26

aliases: empty=185, nonempty=108, invalid=0
acronyms: empty=125, nonempty=168, invalid=0
organization_type: empty=0, nonempty=293, invalid=0
relationships: empty=238, nonempty=55, invalid=0

education: 126
funder: 57
facility: 33
government: 32
nonprofit: 32
company: 28
healthcare: 22
other: 14
archive: 6

Structural checks: PASSED
```

Organization types are overlapping; totals are **not** mutually exclusive.

## 6. University review audit

```text
Review Round 20:
accepted: 69
excluded: 219
needs_review: 5

Accepted university draft: 69 rows
Accepted draft and raw references: PASSED (in the owner's earlier review checks)
Five external-evidence addendum records created and validated
```

These numbers are review status only, not finalized team approval of the inclusion policy. Five special cases remain unresolved.

## 7. Figures generated locally

```text
reports/figures/member1_ror_missingness_before_cleaning.png
Size (bytes): 44148
Figure PNG validation: PASSED

reports/figures/member1_ror_organization_types_before_cleaning.png
Size (bytes): 43192
PNG validation: PASSED
```

The PNGs were created on the user's own computer and are **not bundled in the ZIP**. Both are expected to be present before staging their paths for Git.

## 8. Last observed test suite run

```text
160 passed in 2.31s
```

This pass count was observed **before** the package was created. It is not a promise about future runs; execute `.\.venv\Scripts\python.exe -m pytest -q` again after integration.

## 9. Repeatable presentation commands

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.snapshot_check
.\.venv\Scripts\python.exe -m scripts.member1.extraction_check
.\.venv\Scripts\python.exe -m scripts.member1.profile_check
.\.venv\Scripts\python.exe -m scripts.member1.university_review_check
.\.venv\Scripts\python.exe -m pytest -q
```

Read `docs/member1_phase1_walkthrough.md` alongside `notebooks/member1_phase1_ror_lab_validated.ipynb` for explanations tied to the taught section concepts.


## 10. Round 21 latest execution evidence — supersedes older count summaries

The earlier 69-accepted/5-pending and 160-test blocks above are **historical**.
The latest recorded execution on 2026-11-30 produced:

```text
=== UNIVERSITY REVIEW AUDIT ===
All organizations: 293
Review status counts:
excluded        219
accepted         72
needs_review      2
Accepted university list agrees with source data: PASSED

=== VERIFIED QUALITY REPORT ===
Created: reports/data_quality_report_member1_verified_round21.md
Manifest checks: 11
Accepted: 72 | Excluded: 219 | Pending: 2
VERIFIED REPORT GENERATION: PASSED

=== FULL TEST SUITE ===
163 passed
ROUND 21 STAGING VERIFIED: PASSED
ROUND 21 COMMIT VERIFIED: PASSED
ROUND 21 PUSH VERIFIED
```

The last push was verified by comparing the local and remote heads of
`feature/member1-files` after pushing commit `a7cee37`. This does not
mean that a Pull Request was merged or that the team approved the submission.

The following documentation synchronization is an additional local change:
updates to the source evaluation, history, notebook and corrected SCU link.
It requires a new test run, review and subsequent Member 1-only commit/push.
