# Final fixes log

## Completion release

| Area | Correction and verification |
|---|---|
| Approved matching | Recorded five personally approved decisions under Seif Ahmed Ibrahim. Exact replay produced 67 accepted, 43 unmatched, 1 rejected and zero pending. The fuzzy thresholds were preserved. |
| Official Arabic labels | Added a six-row ROR-keyed evidence register with institutional URLs and retrieval dates. Filled missing fields only, recorded each enrichment in the change log and preserved the raw registry. |
| Integration | Generated `reports/auxiliary_joins.csv`. The independent verifier checked the balance identities of all eight operations. The analytical report retained the main and statistics joins. |
| Country/territory labels | Corrected the generated dictionary, validation rule and figure axis. Source-code formatting remains enforced, EG remains excluded and all nine XK links remain present. |
| Exact replay | The local Python 3.11.9 environment matched nine pins and passed `pip check`. A raw-only isolated replay passed 23 validation checks. Independent checks found no unexplained table changes. Full pytest passed 63 tests. |
| Dataset adoption | Saved the previous release in the audit workspace. The adopted final directory matched the verified replay. Seven final CSVs stayed byte-identical and four had approved label, group, lineage or dictionary changes. |
| GUI | Added academic filters, saved acquisition and integrity evidence, wrangling demonstrations with source excerpts, paginated quality evidence, official figure context, Arabic defense roles and guided presentation. Verification is read-only. |
| Submission | Corrected the Arabic run instructions, routed the legacy defense guide to the authoritative guide, and prepared a cover copy with Project 23 marked. The academic ledger keeps external evidence and administrative work visible. |

## Earlier audit corrections retained


| File or artifact | Finding | Change and verification |
|---|---|---|
| `src/integration.py` and `reports/integration_report.md` | The existing report omitted join types, complete endpoint counts and the distinction between all unlinked affiliations and the review subset. Null-valued DOI inputs could participate when represented by pandas nulls. | Added completeness and uniqueness checks and a generated join ledger covering keys, type, cardinality, input/output and matched/unmatched counts. Nonempty DOI filtering covers blank strings and nulls. The DOI null regression passed and the production overlap stayed at 5,190. |
| `src/transformation.py` | The statistics joins checked many-to-one cardinality, but their input/output and matched/unmatched counts were absent from the report. | Added generated statistics-join rows to the report and excluded empty right-side IDs before matching. Annual and group aggregates reproduced exactly. The missing-key and audit-count regression passed. |
| `src/validation.py` and `reports/row_count_reconciliation.csv` | The reconciliation omitted the full ROR registry and the Wikipedia extraction/reject-log balances. The validation report used inconsistent capitalization for failed checks. | Added four zero-balance checks within the existing reconciliation gate and normalized failure status to `no`. The GUI reads this documented flag without a change to GUI code. All 23 saved validation checks still pass. |
| `src/dates.py` | An offset-free timestamp could be interpreted as a publication day without the date’s time zone being known. | Reject that case explicitly. Timezone-bearing timestamps still convert to UTC before the day is derived. Tested UTC rollover and offset-free failure. |
| `src/pipeline.py` | A future config edit could set Wikipedia requests closer than the required minimum. | Installed an explicit one-second minimum check for live Wikipedia collection. A new regression checks subsecond refusal and another exercises a robots denial before a page fetch. |
| `src/visualization.py`, `reports/figures/01.png`–`03.png`, and `reports/visualization_notes.md` | The dated titles used `2025-2025` and Figure 05’s finding attributed a difference to removed records. | Display `2025` in the three dated titles. Keep single observed points and explain why no time trend can be established. Report the identical numeric citation frequencies for Figure 05. All six regenerated figures were inspected. |
| `docs/readme_template.md` and `README.md` | The single-year and scope-confirmation caveats were missing from the generated README. | Added the caveats, regenerated the README in the replay, checked the counts and headings and rendered three A4 pages. |
| `schedule.md` | Retry wording did not distinguish numeric `Retry-After` from other representations. | Matched the plan to the actual handling and the 300-second stop. |
| `tests/test_academic_audit.py` | The original suite did not exercise every corrected edge case. | Added focused checks for pandas missing DOI and statistics keys, UTC offset handling, robots denial and minimum delay. Retained the original pipeline and GUI test files. |
| Submission documentation and verification log | Outstanding grading requirements and evidence were dispersed. | Created the compliance audit, atomic matrix, Arabic defense guide, final checklist and reproducibility log. Proposed fuzzy decisions are recorded for team sign-off. |

The earlier audit compared the protected baseline, including the then-unsigned decision table. The completion section above records the subsequent approval and verified release. Instructor scope, roster, signatures and publication authorization remain with the team. Git evidence comes from the genuine sibling checkout because this workspace has no Git metadata.
