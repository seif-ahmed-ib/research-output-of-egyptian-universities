# Member 1 — Verified execution evidence (Phase 1)

> **CURRENT HANDOFF — V5 (2026-12-01):** Windows/Python 3.11 V5 combined suite passed 251 tests, pinned ROR SHA256 and offline regeneration passed, 72 accepted university candidates remain provisional. Sections 1–10 record earlier Round 20/21 checkpoints; current execution evidence is in section 11 and `docs/member1_v5_execution_evidence.md`.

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

These historical Round 20 numbers are not the current disposition. Three cases were subsequently accepted in Round 21; two entity-specific questions remain open in V5.

## 7. Figures generated locally

```text
reports/figures/member1_ror_missingness_before_cleaning.png
Size (bytes): 44148
Figure PNG validation: PASSED

reports/figures/member1_ror_organization_types_before_cleaning.png
Size (bytes): 43192
PNG validation: PASSED
```

The PNGs were created from real ROR data and are **present in the reviewed uploaded Member 1 branch ZIP** under `reports/figures/`. No V5 rewrite is necessary while the underlying ROR values are unchanged.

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

Read `docs/member1_phase1_walkthrough_final.md` alongside `notebooks/member1_phase1_ror_lab_validated.ipynb` for explanations tied to the taught section concepts.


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

## 11. V5 — current merged-branch execution results (2026-12-01)

Earlier 160 and 163 tests and Round 20's 69/5 counts are **historical**.
After merging Member 6 `main` at `7fe1b76` on the Member 1 branch:

```text
Local main integration commit: 9ec3ee0
Combined tests before V5: 236 passed
Combined tests after V5: 251 passed
pip check: No broken requirements found
ROR archive version: v2.16 (2026-11-19)
ROR SHA256: 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
Snapshot integrity: PASSED
Egyptian extraction replay: 293 rows / 10 columns; PASSED
University review: 72 accepted, 219 excluded, 2 needs_review
Unmatched separate institution: Hurghada University (1)
Staged verified report: PASSED; 11 manifest checks
Fresh offline regeneration: PASSED; 293 / 72
Safe repeat-run (--verify-existing): PASSED
Real ROR reusable profile: PASSED; 293 rows
Synthetic same-source OpenAlex before/after: PASSED; fixture only
V5 acceptance evidence: VERIFIED
```

The exact terminal results and run-time provenance are in
`docs/member1_v5_execution_evidence.md`. The correction-by-ID explanations,
API signatures for M2/M3, and reproduction commands are in
`docs/member1_v5_final_handoff.md`. ROR facts are real; future-source
examples are explicitly synthetic. **This does not claim that the V5
corrections were pushed or merged into `main`.**

## V5-A01–A05 targeted acceptance addendum

The previously recorded 251 passing tests predate these five additional
independent edge-case findings. The **actual** new Windows/Python 3.11 run,
including focused suite, full suite, optimizer cases, strict JSON consumers,
ROR raw SHA before/after and isolated regeneration, is captured by the
exclusive-new `docs/member1_v5_targeted_execution_evidence.md` generated
by `scripts/member1/v5_targeted_acceptance.py` after every check succeeds.
The previous `docs/member1_v5_execution_evidence.md` is retained as historical.

## M3 main integration — Member 1 ROR-only verification boundary

After integrating `main` at `8673a3e` into Member 1 as local merge
`cb30935`, a previously passing optimized verified report test failed:
`manifest_registered_files` reported three unregistered raw paths under
`data/raw/wikipedia/` (two HTML snapshots and a nested `MANIFEST.csv`).
Those files were introduced by the Member 3 PR #8; this is a **shared
inventory/integration** issue, not a change to Member 1's pinned ROR data.

Member 1 updated only `scripts/member1/quality_report_generate_verified.py`
to call `check_manifest_integrity` against a **complete isolated ROR-only
snapshot inventory** (temporary copies; no links). It still rejects changed
ROR hashes, malformed ROR metadata, symlinks, extra/unregistered ROR raw files,
invalid candidate rows or locators. It does not silently mark the global
cross-source raw inventory as valid. The report explicitly labels its manifest
check ROR-scoped; global MANIFEST completeness remains unresolved until Member
6 coordinates registration/validation for Member 3's Wikipedia snapshots.

Regression tests: `tests/test_member1_ror_manifest_scope.py` confirm the global
gate fails for unrelated Wikipedia files while ROR-only verification passes,
and ROR tampering, unregistered ROR files and missing ROR manifest records fail.
The existing V5-A01–A05 tests remain in scope.

**Post-merge evidence** (to be generated only by successful actual execution):
`docs/member1_v5_targeted_execution_evidence_merged_main.md`. This is distinct
from the earlier evidence file for the pre-integration 288 tests. Do not claim
the merged full suite passes until verified on Windows/Python 3.11.

Test command from repository root (use a NEW outside-Git stage directory):

```powershell
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_member1_ror_manifest_scope.py tests/test_member1_v5_targeted.py
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -B -m scripts.member1.v5_targeted_acceptance `
    --stage "../Member1_V5_Merged_Stage_NEW" `
    --evidence "docs/member1_v5_targeted_execution_evidence_merged_main.md"
```

The public shared M3/M6 raw-manifest gate should **still report the three
unregistered Wikipedia paths** until Member 6 resolves the source registration
policy. No M3/M6 modules, raw files or shared manifest are changed here.

## Merged-main acceptance — actual Member 1 verification

- Current Phase 1 / Member 1 branch includes the Member 3 merge at
  `cb30935` (main `8673a3e`), with earlier focused corrections `adf3306`.
- The team-wide raw MANIFEST still has 3 unregistered Wikipedia paths;
  **this M3/M6 inventory issue remains open**. The Member 1 verified report
  checks a complete ROR-only inventory; it does **not** certify all team inputs.
- Acceptance runner now accepts exactly the previously approved original
  evidence filename and the immutable `docs/member1_v5_targeted_execution_evidence_merged_main.md`
  filename. Neither can overwrite a previous evidence file; all other paths fail.
- Actual successful Windows/Python 3.11 rerun after the merge:
  **37 focused A01–A05 tests passed**, **473 full-suite tests passed**,
  **4 skipped**, dependencies checked, ROR pinned SHA256 unchanged.
- Fresh isolated reconstruction and safe verify-existing repeat, staged report,
  optimized `python -O` report, real ROR profiling and synthetic-only profiling
  are documented in `docs/member1_v5_targeted_execution_evidence_merged_main.md`. The previous evidence file was preserved.
- Project data stay at 293 Egyptian organizations / 72 provisional candidates /
  219 excluded / 2 pending; unmatched Hurghada remains separate.
- Existing PR #6 requires Member 6 review/approval; no direct main edit or merge.
