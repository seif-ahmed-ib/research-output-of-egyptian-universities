# Member 1 Phase 1 — Current Handoff Index (Round 21)

**Current status as of 2026-11-30:** The Phase 1 ROR extraction, candidate selection,
profiling and verification are implemented. The current review is **72 accepted,
219 excluded, 2 institution-specific ROR cases pending**, plus **1 unmatched university**
tracked separately. These are candidate/eligibility counts, not a final national count.

## Current canonical Member 1 artifacts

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
license to overwrite teammate work. The leader should choose whether to
combine/rename the Member 1 reports into those team-owned canonical paths.

## Outstanding dependencies and next step

- Clarify the true university entity attribution for Zewail City.
- Verify El Asher University's eligible historical activity dates relative to
  the project's accepted research collection window.
- Match Hurghada University's identity across other sources before introducing
  any ROR identifier.
- Add after-cleaning metrics **only after** receiving actual outputs from other members.
- Re-run project tests and notebook; commit/push on `feature/member1-files` only,
  and open a Pull Request for leader review. Never push to main directly.
