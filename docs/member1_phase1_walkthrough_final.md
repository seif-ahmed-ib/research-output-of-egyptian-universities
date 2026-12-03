# Project 23 — Member 1 Phase 1: Code & Defense Walkthrough

> **CURRENT HANDOFF — V5 (2026-12-01):** 293 Egyptian ROR organizations; 72 provisional accepted, 219 excluded and 2 evidence reviews. V5 corrected the implementation, not the authoritative Round 21 selection; the merged suite passed 251 tests. Historical Round 20/21 checkpoints remain traceable below.

**Purpose:** Explain **what was executed, why, and how to demonstrate it** to the instructor. This is a new Member 1 note, not a replacement for `README.md`, `docs/data_contracts.md` or the team's shared reports.

## 1. What belongs where?

| Repo path | Why this exists |
|---|---|
| `src/files.py` | Production-grade helpers the user already implemented and tested: hashing, no-overwrite snapshot download, ZIP extraction, conversion and CSV export |
| `src/profiling.py` | Production profiling functions already implemented and tested, including missingness, JSON arrays, structure, type distribution, and plots |
| `tests/test_member1_*.py` | Existing user-created tests for the code above (historical Round 20 test run: 160; V5 combined suite: 251) |
| `scripts/member1/snapshot_check.py` | Offline demonstration of file provenance and ZIP integrity |
| `scripts/member1/extraction_check.py` | Demonstrate a repeatable raw ZIP → Egyptian records comparison |
| `scripts/member1/profile_check.py` | Demonstrate data-quality metrics with pandas |
| `scripts/member1/university_review_check.py` | Demonstrate reviewed inclusion statuses without changing decisions |
| `scripts/member1/quality_report_generate.py` | Recompute a **new** report from current files |
| `notebooks/member1_phase1_ror_lab_validated.ipynb` | A section-style interactive workbook with short cells and visible output |
| `reports/data_quality_report_member1_verified_round21.md` | Current real ROR report; V5 adds reproducible staged verification, not fabricated new source counts |

**Do not copy the 1,673-page PowerShell log into the repo.** It is an audit trail with experiments and failed attempts, not the final implementation. The existing repository files are the primary source of truth; these scripts illustrate and reproduce their behavior.

## 2. Week 01 — Foundations and discovery

Section-style ideas: `pd.DataFrame`, `df.head()`, `.shape`, `.dtypes`, `.isna().sum()`, `.nunique()`, `value_counts()`, filtering with `.loc[]`.

```python
import pandas as pd

df = pd.read_csv('data/interim/ror_egyptian_organizations.csv', dtype='string')
print(df.shape)                            # Actual observed: (293, 10)
print(df[['ror_id','name_en']].head(5))   # Peek without changing source
print(df.isna().sum())                   # Missing values
print(df['country_code'].value_counts())
```

**Why 293?** `country_code == "EG"` selects Egyptian ROR **organizations**; 126 have the **education** type, but that includes more than universities. In historical Round 20 there were 69 accepted and five pending; current V5 uses the 72 accepted *provisional* Round 21 candidates, with two entity-specific cases pending.

## 3. Week 02 — File ingestion, ZIP and JSON

The ROR source is an immutable versioned ZIP containing JSON and CSV. The successful script uses `hashlib.sha256`, `zipfile.ZipFile`, `json`, and `pathlib.Path` rather than editing the original.

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.snapshot_check
.\.venv\Scripts\python.exe -m scripts.member1.extraction_check
```

What to show: valid ZIP, expected SHA256, iteration over `locations` with `geonames_details.country_code == 'EG'`, mapping `names` to two preferred language columns, and a JSON `raw_ref` pointing to the ZIP member and array index.

**Important nuance:** `json.load` inside the current `iter_egyptian_ror_records()` loads the full JSON array; it was successful on this snapshot but may require memory. This is not a streaming parser.

**Why no overwrite?** Raw snapshots must retain the exact downloaded bytes for the instructor's hash check. For interim data, no-overwrite is the current safety policy to preserve teammates' work; the team's eventual shared pipeline may use a coordinated regeneration strategy.

## 4. Week 05 — Data quality (not destructive cleaning)

The notebook follows the familiar section patterns without mutating the raw records:

```python
print(df.isna().sum())
print(df.duplicated().sum())
print(df['ror_id'].duplicated().sum())
print(df['organization_type'].head(3))
```

Then use tested functions:

```python
from src.profiling import profile_columns, profile_json_arrays
from src.profiling import profile_dataset_structure, profile_organization_types

profile_columns(df)
profile_json_arrays(df, ['aliases','acronyms','organization_type','relationships'])
profile_dataset_structure(df, key_column='ror_id')['summary']
profile_organization_types(df)
```

Run in terminal:

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.profile_check
```

**Observed (2026-11-30):** 293 × 10; 0 exact duplicates; 0 missing or duplicated ROR IDs; `name_ar` missing 137; `name_en` missing 33; both preferred names missing in 26 records; zero invalid JSON arrays; zero invalid raw refs; nine distinct ROR organization types.

**What is missing vs empty?** `pd.isna()` detects null; a string cell containing `[]` is a valid non-null JSON array whose length is zero. This explains why 185 `aliases` are empty while the column has 0 missing values.

**Why is `former_names` 100% missing?** The current code returns `None` for this column. This is a mapping limitation, not a proven absence of historical names.

**Why no numeric/date ranges?** The current ten-column interim schema is intentionally loaded as strings. The function only calculates min/max for numeric and datetime-typed columns; it does not guess how to convert arbitrary source text.

## 5. Review audit / policy decisions

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.university_review_check
```

The current script verifies all 293 unique review entries, the 72 accepted provisional ROR IDs against source rows and original raw references, and known status labels. The two outstanding cases (Zewail City identity and El Asher historical dates) require independent evidence; the code does not silently accept them.

`reports/ror_university_review_round20.csv` remains **69 accepted / 219 excluded / 5 needs_review**. Do **not** hand off the draft as a finalized university scope without team agreement.

## 6. Charts and report regeneration

The Member 1 figures were generated and validated on the user's local repository:

- `reports/figures/member1_ror_missingness_before_cleaning.png`
- `reports/figures/member1_ror_organization_types_before_cleaning.png`

Both use the real ROR source CSV and are committed under `reports/figures/` in the uploaded Member 1 branch snapshot. V5 code fixes do not require redrawing them because the underlying source values are unchanged.

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.quality_report_generate --output reports/data_quality_report_member1_regenerated.md
```

This command **creates a fresh report file** from your current inputs. It refuses an existing path. Do not write back into the team's shared report until its owner approves.

## 7. Reproducing tests and auditing Git

```powershell
.\.venv\Scripts\python.exe -m pytest -q
git branch --show-current
git status --short
git diff --check
```

Historical Round 20 run: **160 passed**; current Windows/Python 3.11 V5 combined run: **251 passed**. Rerun after any future code changes. `git diff --check` does **not** check untracked file contents. `??` = untracked; review the exact filenames before staging them. Do not run `git add .`, `git reset --hard`, or any deletion/overwrite command.

## 8. Defense quick questions

**Q: What is the difference between 152,297, 293, 126 and 72?** 152,297 = global ROR records in v2.16. 293 = Egyptian organizations from locations. 126 = records with `education` type (not all universities). 72 = current *provisional* accepted university candidates; 69 was historical Round 20.

**Q: Why preserve `raw_ref`?** It links each extracted row to a ZIP file, a JSON array index and a source ROR ID so it can be traced to its raw record.

**Q: Why can one organization appear in more than one type chart bar?** `organization_type` is a JSON list, so e.g. `education` and `funder` can both apply.

**Q: Did you replace missing names?** No. We preserved values/languages from ROR; missing preferred-language columns are measured, not invented.

**Q: Is Member 1 done?** The independently executable V5 corrections passed 251 local tests and are ready for PR review. Two institution-specific evidence decisions and team-controlled research dates, matching, real downstream profiling and final reports remain pending; they are not claimed complete.

**Q: Which parts come from the sections?** DataFrame inspection and `value_counts` (Week 01); CSV/ZIP/JSON read and provenance (Week 02); missingness and duplicate checks (Week 05). `src` functions are project-specific adaptations and our checks are more detailed than the minimal in-class examples.

## 9. Sources used to build this walkthrough

- Course pack: `Data_Wrangling_Projects.pdf`, Project 23, page 26, and common assessment rules pp. 1–2.
- `Project23_Research Output of Egyptian Universities_Team_Plan.pdf`, Phase 1, page 2.
- `Project23_Member1_Phase1_files.md`.
- The user's execution log `Windows PowerShell 5.docx` (not committed to the repository).
- Course section notebooks: `Week01_Foundations_Discovery.ipynb`, `Week02_Student_File_Ingestion.ipynb`, `Week05_Student_Data_Cleaning.ipynb`.


## 10. Round 21 current walkthrough — supplement to historical sections

The earlier 69 / 219 / 5 figures describe **Round 20**, not the current handoff.
The current source of truth is **72 accepted, 219 excluded, 2 pending**, with
**one separately documented unmatched university** (Hurghada University).

- Review CSV: `reports/ror_university_review_round21.csv`.
- Official university list: `data/interim/ror_universities.csv` (72 rows).
- Scope case evidence: `reports/ror_scope_decisions_round21.csv`.
- Unmatched register: `reports/ror_unmatched_universities_round21.csv`.
- Latest verified quality report: `reports/data_quality_report_member1_verified_round21.md`.
- Source evaluation: `reports/source_evaluation_member1_round21_handoff.md`.
- Notebook: `notebooks/member1_phase1_ror_lab_validated.ipynb` (updated and re-executed for Round 21).

### Reproduction from the repository root

```powershell
& .\.venv\Scripts\python.exe -B -m scripts.member1.snapshot_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.extraction_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.profile_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.university_review_check
& .\.venv\Scripts\python.exe -B -m pytest -q
```

**Evidence last observed before this documentation sync:** 163 tests passed,
11 manifest checks passed. Re-run tests after any future change.
Two actual institution-specific checks remain open. They are not pending
policy-definition questions; they need official identity/date evidence.

## 11. V5 current walkthrough — updated tools and reproduction

The previous sections describe the teaching exercises and retain Round 20/21
history. **Current implementation** extends them with immutable snapshot and
sequential manifest APIs in `src/files.py`, repeatable ROR regeneration in
`scripts/member1/regenerate_v5.py`, and reusable profiling in
`scripts/member1/reusable_profile.py` (machine-readable schema
`member1.profile.v1`). The full V5 finding map and M2/M3 usage are in
`docs/member1_v5_final_handoff.md`.

### Verification on Windows from the repository root

```powershell
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -B -m scripts.member1.snapshot_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.extraction_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.profile_check
& .\.venv\Scripts\python.exe -B -m scripts.member1.university_review_check
```

For fresh offline reconstruction, run `scripts.member1.regenerate_v5` into a
**new, isolated staging folder**, then run with `--verify-existing`; generate
the verified report against those staged ROR/accepted CSVs. See the exact
commands and arguments in `docs/member1_v5_final_handoff.md`; never point the
staging output at an existing official or team-owned report.

`reusable_profile.py` can profile actual available ROR source files and
compare like-for-like **synthetic** source before/after fixtures. This is a
reusable capability for future Member 6 use, *not* real downstream results.

**Latest locally observed V5 checks (2026-12-01):** 251 tests passed,
11 manifest checks, 293 Egyptian organizations, 72 provisional accepted,
219 excluded, 2 still pending; unchanged SHA256. Data-contract fields,
review decisions and report values are unchanged by the V5 code patch.

## V5-A01–A05 targeted acceptance addendum

For the latest five-case fixes and Member 3 HTML locator example, see
`docs/member1_v5_final_handoff.md`. The strict JSON profiler now uses
`--provenance real|synthetic`; the synthetic output must be a fresh empty
folder **outside** the official reports directory (and its aliases).
Use `python -B -m scripts.member1.v5_targeted_acceptance` with a new stage
outside Git to run focused/full tests, optimized report checks, raw ZIP hash,
regeneration/repeat, and real/synthetic profiles. It writes the new independent
run record `docs/member1_v5_targeted_execution_evidence.md` only on success.
Historical V5 ROR outputs and 251 tests are a baseline, not the new result.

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
