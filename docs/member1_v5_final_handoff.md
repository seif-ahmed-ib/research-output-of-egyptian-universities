# Member 1 / Phase 1 — V5 correction handoff

**Reviewed branch baseline:** `feature/member1-files` at `2282eb8` before sync.
**Main merged locally by developer:** `7fe1b76` via merge commit `9ec3ee0`.
**Reported combined regression baseline on Windows / Python 3.11:** 236 passed (before V5 modifications).
**ROR:** v2.16 snapshot pinned SHA256 `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`.

> **V5 actual local result (2026-12-01): 251 tests passed**, `pip check` passed, ROR regeneration/repeat-run/verified report passed. This is not GitHub PR approval. See `docs/member1_v5_execution_evidence.md` and the full history in `docs/member1_phase1_complete_worklog.md`.

## Ownership and compatibility

These changes affect Member 1 files and tests only. `src/pipeline.py`, `src/validation.py`, `src/logging_utils.py`, and their Member 6 tests are **not modified**. Shared logging conventions should be used by orchestration code; Member 1 library functions do not configure global handlers. Integration across ROR, OpenAlex, Crossref and Wikipedia is owned by Member 6, with downstream candidate schema and cleaning owned by Members 4/5. The full-source `verify_raw_data` adapter is not an appropriate ROR-only acceptance check.

## Finding tracking

| Finding | Resolution / artifact |
|---|---|
| M1-001 | Preserve `former_names` as null where unavailable. ROR Egypt subset name types were `label`, `ror_display`, `acronym`, `alias`; **no former-name type** is exposed in the pinned snapshot. The `Capital University` ROR record also lists `Helwan University` as an `alias`, which does *not* prove an explicitly sourced historical relationship. No aliases are relabeled. |
| M1-002 | Existing MANIFEST timestamp is an **estimated filesystem mtime**, never claimed as verified HTTP retrieval. `save_raw_snapshot_bytes` returns the true UTC acquisition time for new files; manifest record builder validates offset-aware timestamps. |
| M1-003 | `src/files.py` implements canonical paths, `save_raw_snapshot_bytes`, `build_manifest_record`, `register_manifest_record`. Appending a new row is sequential, idempotent and atomic, retaining original metadata on reuse. Source URL/timeout are optional caller inputs; `download_snapshot` accepts timeout or `config` but retains legacy defaults. |
| M1-004 | `canonical_project_path` / `canonical_raw_ref` standardize project-relative paths and canonical compact JSON, preserve IDs and ZIP locator; explicit project root rejects outside paths. |
| M1-005 | Current Member 1 ROR quality and source evaluation reports remain in `reports/data_quality_report_member1_verified_round21.md` and `reports/source_evaluation_member1_round21_handoff.md`. **Official** `reports/data_quality_report.md` and `reports/source_evaluation.md` were locally untracked/occupied in the developer working copy and must not be overwritten without ownership confirmation. M6 owns consolidation. |
| M1-006 | `scripts/member1/regenerate_v5.py` generates fresh `ror_egyptian_organizations.csv` and `ror_universities.csv` under an explicit isolated output directory; `--verify-existing` repeats extraction/decision validation without writing. |
| M1-007 | Round 21 machine-readable decision input stays `reports/ror_university_review_round21.csv`. 72 accepted **provisional** IDs, 219 excluded, 2 pending. Zewail City (`04w5f4y88`) remains subject to university-versus-city attribution; El Asher (`042967d53`) awaits official dates and collection scope. Hurghada University is an unmatched, **separate** record, not a fabricated ROR ID. Arab Academy for Management, Banking and Financial Sciences stays provisionally accepted. |
| M1-008 | Reusable same-source profiler: `scripts/member1/reusable_profile.py`. Schema `member1.profile.v1` with keys `before`, optional `after` / `comparison`; each summary holds row/column counts, duplicate rows/keys, missing keys, column missingness, dtypes, parsed numeric validity/ranges/means, parsed UTC date validity/ranges and nested JSON-array distribution. Missing values are excluded from numeric/date counts, and empty `[]` arrays are valid. Fixtures in `tests/fixtures/member1_v5/` are **synthetic**. |
| M1-009 | Closed; historical Round 20 artifacts kept. |
| M1-010 | Verified report invokes full raw extraction and candidate-row comparison, detecting changed names and changed ZIP locator even if ID/file remain unchanged. |
| M1-011 | `profile_check` checks required nested arrays for *both missing and invalid*, checks missing country codes explicitly; nullable names/former names remain valid. |
| M1-012 | Runtime `assert` gates replaced with explicit error checks in Member 1 CLIs; `python -O` invalid-input tests added. |
| Codex M1-05 | Exclusive `os.link` publication retained. If hard links are unsupported, error explains the filesystem requirement; no unsafe overwrite fallback. |

## Shared function signatures for M2 and M3

```python
from src.files import (canonical_project_path, canonical_raw_ref,
                       save_raw_snapshot_bytes, build_manifest_record,
                       register_manifest_record, download_snapshot)

# M2 ROR / API: if a provider publishes an SHA256, pass it to the
# immutable snapshot helper; use the project's sequential manifest writer.
entry = save_raw_snapshot_bytes(http_response_bytes, "data/raw/openalex/dated_page.json", expected_sha256=None)
record = build_manifest_record(entry["path"], "https://api.openalex.org/...",
           entry["retrieved_at_utc"], rows=10, project_root=".")
register_manifest_record("data/raw/MANIFEST.csv", record, project_root=".")

# M3 Wikipedia HTML: external SHA256 is optional; derive the stored digest
# from the raw bytes. On reuse, preserve metadata from existing MANIFEST.
entry = save_raw_snapshot_bytes(html_bytes, "data/raw/wikipedia/dated_page.html")
# Existing files return retrieved_at_utc=None; reuse registered metadata,
# not a new invented acquisition date.
```

The MANIFEST writer requires sequential use. It validates unique headers, paths, hashes and keeps previous entries intact on failure. Do not write a row for `.gitkeep`. Callers can obtain API timeout settings from `config.yaml` and pass them through `download_snapshot(..., config=config)`; API retry/pagination and Wikipedia robots/rate-limit compliance belong to M2/M3.

## Reproducible acceptance commands — from repo root

```powershell
$ErrorActionPreference = 'Stop'
$py = '.\.venv\Scripts\python.exe'
& $py -B -m pytest -q -p no:cacheprovider
& $py -m pip check
& $py -B -m scripts.member1.snapshot_check
& $py -B -m scripts.member1.extraction_check
& $py -B -m scripts.member1.profile_check
& $py -B -m scripts.member1.university_review_check

# Choose a NEW isolated location; never overwrite official derived tables.
New-Item -ItemType Directory -Force -Path 'reports/member1_v5_local_staging' | Out-Null
& $py -B -m scripts.member1.regenerate_v5 --staging-dir 'reports/member1_v5_local_staging'
& $py -B -m scripts.member1.regenerate_v5 --staging-dir 'reports/member1_v5_local_staging' --verify-existing
& $py -B -m scripts.member1.quality_report_generate_verified `
  --interim 'reports/member1_v5_local_staging/ror_egyptian_organizations.csv' `
  --universities 'reports/member1_v5_local_staging/ror_universities.csv' `
  --output 'reports/member1_v5_local_staging/verified_quality.md'

# Example: real ROR source.
New-Item -ItemType Directory -Force -Path 'reports/member1_v5_ror_profile' | Out-Null
& $py -B -m scripts.member1.reusable_profile `
  --input data/interim/ror_egyptian_organizations.csv --label ROR `
  --stage before --provenance real --keys ror_id `
  --json-cols aliases acronyms organization_type relationships `
  --output-dir reports/member1_v5_ror_profile

# Synthetic same-source before/after example for M5.
New-Item -ItemType Directory -Force -Path '../Member1_V5_Synthetic_Profile_NEW' | Out-Null
& $py -B -m scripts.member1.reusable_profile `
  --input tests/fixtures/member1_v5/synthetic_openalex_before.csv `
  --after tests/fixtures/member1_v5/synthetic_openalex_after.csv `
  --label synthetic_OpenAlex --stage synthetic_before --provenance synthetic `
  --official-reports-dir reports --keys work_id `
  --numeric citation_count --dates publication_date --json-cols authorships `
  --output-dir ../Member1_V5_Synthetic_Profile_NEW
```

Run staging commands only against fresh **empty** folders, not old output directories. Future real downstream profiling is performed by M6 when M2/M3/M4 data becomes available. Keep staging results local, not in the PR unless agreed.

## Verification on developer's actual merged checkout — completed locally

- Confirmed Windows/Python 3.11 post-patch combined suite: **251 passed** (236 was the pre-patch merged baseline).
- Confirmed original raw SHA256 before and after offline regeneration; 293 ROR rows, 72 provisional candidates and staged report manifest checks agree.
- Real ROR and synthetic before/after profiling both passed; the example is explicitly synthetic. Stage only reviewed Member 1 files, never local drafts.
- Stop and report if any Merge conflict, untracked-file collision or test failure arises.
- `git push` the final corrections to `feature/member1-files` only. Existing open PR will update automatically; the team leader owns approval and merge.

## Optional one-command acceptance evidence

After applying the V5 patch, run from the repository root against a **new** stage:
`python -B -m scripts.member1.v5_targeted_acceptance --stage ../Member1_V5_Targeted_Stage_NEW --evidence docs/member1_v5_targeted_execution_evidence.md`

This records full combined tests, SHA256 checks, fresh ROR extraction, repeat verification, verified staged report, and real-vs-synthetic profiling results without changing any official source files. Do not commit staging outputs, only the intended Member 1 documentation and code.

## V5-A01–A05 targeted acceptance addendum

This narrow follow-up applies to the independently reviewed `ef69782` baseline
and **does not alter** the pinned ROR zip, university decisions or candidate CSV.
PR #6 is held for Member 6's independent focused review; a local test pass
is not merge approval. The earlier **251 passed** remains the historical V5
baseline, not the post-correction test count.

| Finding | M1 fix and coverage |
|---|---|
| V5-A01 | `src/files.py`: validates every existing MANIFEST row and raw hash, including unrelated rows, before reuse or append. Six columns, canonical path, source URL, offset-aware timestamp, SHA, nullable nonnegative integer `rows`, uniqueness and valid bytes. Atomic sequential writes. |
| V5-A02 | `canonical_raw_ref(file_path, locator, source_id=None, project_root=None)` accepts ROR `filename.json#/0` and HTML `table1/row1`, with compact sorted JSON and project-relative file; invalid/outside-root rejected. |
| V5-A03 | `university_review_check.audit` enforces exact ordered ten-column schema imported from `scripts.member1.extraction_check.COLUMNS` before full row comparisons; optimized verified reporter also rejects missing/duplicate/extra columns. |
| V5-A04 | Generic profile excludes nonfinite numeric data, emits strictly valid JSON (`allow_nan=False`), accepts mixed ISO calendar/offset-aware UTC timestamps (`format="mixed"`, naive date = midnight UTC), and uses JSON null for unavailable ranges. |
| V5-A05 | One run-level `provenance="real"` or `"synthetic"`, shared by before/after/comparison. Legacy callers without an explicit argument infer the mode ONCE, not separately per side. Synthetic output is rejected inside the `config.yaml` official `paths.reports` root, aliases/descendants, and any extra supplied protected root. Outputs must be pre-created empty directories. |

### Shared M2/M3 raw_ref API (explicit project_root)

```python
from pathlib import Path
from src.files import canonical_raw_ref, register_manifest_record
root = Path.cwd().resolve()
html_path = root / "data/raw/wikipedia/cached_2026.html"
# After M3 saves immutable HTML bytes using save_raw_snapshot_bytes:
ref = canonical_raw_ref(html_path, "table1/row1", project_root=root)
# Output JSON: {"file":"data/raw/wikipedia/cached_2026.html","locator":"table1/row1"}
# For ROR: canonical_raw_ref("data/raw/ror/v2.16.zip", "ror.json#/939", source_id=ror_id, project_root=root)
```

The HTML table/row indexes are 1-based positive integers; ZIP JSON array
indexes are 0-based. Both are immutable **file + locator** identities. M3
implements HTML extraction and M6 reviews integration; M1 does not modify
other members' modules. Manifest registration is sequential, not concurrency-safe.

### Generic profiler interface for M5/M6

```python
from scripts.member1.reusable_profile import run
# Create a fresh, empty output directory OUT outside reports/ first.
result = run(input_csv, "synthetic_OpenAlex", "synthetic_before", OUT,
    keys=["work_id"], numeric=["citation_count"], dates=["publication_date"],
    after_csv=after_csv, provenance="synthetic", official_reports_dir="reports")
```

CLI requires `--provenance real|synthetic`; synthetic examples must use an
isolated output directory **outside** configured official reports. Prefer an
outside-repo location (for example `../Member1_V5_Synthetic_Profile_NEW`).
ROR-only profiling: `--provenance real`. Numeric `inf`, `-inf`, and textual
invalids are invalid; blank entries are missing, not invalid. Mixed ISO
`YYYY-MM-DD` and ISO 8601 datetime with `Z` or offset are normalized to UTC.

### Verify the five corrections

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m pytest -q -p no:cacheprovider tests/test_member1_v5_targeted.py
& $py -B -m pytest -q -p no:cacheprovider
& $py -m pip check
& $py -B -m scripts.member1.v5_targeted_acceptance `
  --stage "../Member1_V5_Targeted_Stage_NEW" `
  --evidence "docs/member1_v5_targeted_execution_evidence.md"
```

This acceptance runner records **actual** Windows/Python 3.11 test counts,
optimized reporter checks, pinned archive SHA before/after, fresh offline ROR
and candidate generation, repeat-run, verified staged report and real/synthetic
profiles, without touching committed ROR data. The new evidence file is only
created after every check succeeds. Prior `docs/member1_v5_execution_evidence.md`
remains historical V5 evidence. See the new targeted evidence for current results.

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
