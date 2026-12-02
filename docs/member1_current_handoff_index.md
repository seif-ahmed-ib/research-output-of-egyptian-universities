# Member 1 Phase 1 — Current Handoff Index (V5)

**Current status as of 2026-12-01:** Member 1 ROR extraction and V5
corrective code are locally verified. **251/251 tests passed**, while the ROR
review remains **72 provisional accepted / 219 excluded / 2 pending** plus
**one unmatched outside ROR**. No final national or downstream count is claimed.

## V5 — active delivery (2026-12-01)

**Status:** Member 1 V5 fixes implemented and locally validated; **251 tests
passed** on Windows/Python 3.11. The PR requires leader review and merge. The
previous merged baseline was `origin/main` at `7fe1b76`, integrated locally
as `9ec3ee0`. All 72 accepted candidates are still **provisional**.

| Current purpose | Latest Member 1 artifact |
|---|---|
| Complete chronological Round 1–21 and V5 work history | `docs/member1_phase1_complete_worklog.md` |
| V5 issue-by-issue fixes, M2/M3 helper signatures and pending decisions | `docs/member1_v5_final_handoff.md` |
| Actual 251-test run and offline-generation evidence | `docs/member1_v5_execution_evidence.md` |
| V5 student walkthrough and demo commands | `docs/member1_phase1_walkthrough_final.md` |
| V5 execution narrative (Round 20/21 history still included) | `docs/member1_run_evidence_final.md` |
| Validated ROR notebook (13 code cells; Round 21 review data) | `notebooks/member1_phase1_ror_lab_validated.ipynb` |
| Safe immutable snapshots / canonical raw-ref / manifest API | `src/files.py` |
| Repeatable isolated ROR and university reconstruction | `scripts/member1/regenerate_v5.py` |
| Reusable generic real/synthetic profiling interface | `scripts/member1/reusable_profile.py` |
| Full V5 acceptance interface | `scripts/member1/v5_acceptance.py` |
| V5 regression coverage and synthetic fixtures | `tests/test_member1_v5.py`, `tests/fixtures/member1_v5/` |
| Current ROR source quality report (same underlying Round 21 data) | `reports/data_quality_report_member1_verified_round21.md` |
| Current ROR source assessment (same underlying Round 21 data) | `reports/source_evaluation_member1_round21_handoff.md` |

**Actual data:** ROR v2.16, 293 Egyptian organizations / 10 columns; 72
provisional candidates, 219 excluded and 2 institution-specific reviews;
Hurghada is one unmatched external institution. Original ZIP SHA256 is unchanged:
`40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`.

**Reports:** The official shared destinations `reports/source_evaluation.md`
and `reports/data_quality_report.md` are occupied/untracked on the owner's
machine; neither was overwritten. Existing Member 1 report fallbacks were
approved in V5. Future team-wide consolidation is owned by M6. Neither
real downstream before/after cleaning statistics nor cross-source verification
are claimed by this Member 1 delivery.

**Remote status:** This section was prepared before the V5 corrective commit
and push. A local test pass or staged file is **not** evidence of PR approval.

## Round 21 data artifacts (still current for ROR input)

| Purpose | Latest Member 1 file |
|---|---|
| Raw ROR release | `data/raw/ror/v2.16-2026-11-19-ror-data.zip` |
| ROR manifest entry | `data/raw/MANIFEST.csv` |
| All Egypt-located organizations | `data/interim/ror_egyptian_organizations.csv` |
| Accepted ROR university candidates | `data/interim/ror_universities.csv` |
| Round 21 institutional status | `reports/ror_university_review_round21.csv` |
| Special cases and recorded evidence | `reports/ror_scope_decisions_round21.csv` |
| Unmatched, pending cross-source ID matching | `reports/ror_unmatched_universities_round21.csv` |
| Verified ROR data-quality profiling | `reports/data_quality_report_member1_verified_round21.md` |
| Updated source assessment | `reports/source_evaluation_member1_round21_handoff.md` |
| Scope rules and exception handoff | `docs/member1_round21_scope_handoff.md` |
| Chronological troubleshooting + Round 21 work | `docs/member1_phase1_complete_worklog.md` |
| Reproducing/defense walkthrough | `docs/member1_phase1_walkthrough_final.md` |
| Actual execution evidence | `docs/member1_run_evidence_final.md` |
| Executed exploration notebook | `notebooks/member1_phase1_ror_lab_validated.ipynb` |

## Historical files retained intentionally

- `reports/source_evaluation_member1_round20_handoff.md` and
  `reports/data_quality_report_member1_verified_final.md` contain earlier counts;
  they are historical, not the current submission version.
- The Round 20 review and earlier worklog steps are preserved for reproducibility.
- Local scratch CSVs and an older unvalidated notebook should stay untracked,
  without deletion unless their owners decide otherwise.

## Submission path coordination

The **team plan** names `reports/source_evaluation.md` and
`reports/data_quality_report.md`. These are shared deliverable paths, not a
license to overwrite teammate work. V5 permits Member 1 fallbacks where local shared paths are occupied;
M6 is responsible for eventual team-wide consolidation.

## Outstanding dependencies and next step

- Clarify the true university entity attribution for Zewail City.
- Verify El Asher University's eligible historical activity dates relative to
  the project's accepted research collection window.
- Match Hurghada University's identity across other sources before introducing
  any ROR identifier.
- Add after-cleaning metrics **only after** receiving actual outputs from other members.
- Re-run project tests and notebook; commit/push on `feature/member1-files` only,
  and open a Pull Request for leader review. Never push to main directly.

## V5-A01–A05 targeted acceptance addendum

Latest implementation: focused five-finding correction on top of `ef69782`,
with strict-manifest, HTML raw_ref, full candidate schema, numeric/date profile,
and synthetic output-protection checks. **Current proof:**
`docs/member1_v5_targeted_execution_evidence.md` (actual run evidence only;
not a claim that PR #6 has been merged). Prior 251-test ROR evidence remains
`docs/member1_v5_execution_evidence.md`. Detailed shared signatures,
updated examples and the five acceptance IDs: `docs/member1_v5_final_handoff.md`.
The canonical 293/72 and 219/2+1 provisional scope is unchanged.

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
