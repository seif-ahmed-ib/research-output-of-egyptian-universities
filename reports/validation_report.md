# Validation report

| check | passed | failing_rows | severity | rule |
|---|---|---|---|---|
| raw_files_match_manifest | yes | 0 | critical | every raw file has its recorded SHA-256 |
| dataset_not_empty | yes | 0 | critical | works, universities and links have rows |
| work_id_unique | yes | 0 | critical | primary key |
| doi_valid_and_unique | yes | 0 | critical | non-null DOI matches 10.x/y and appears once |
| publication_year_in_range | yes | 0 | critical | valid date, matching precision, 1950..now and inside the window |
| citation_count_non_negative | yes | 0 | critical | null or integer >= 0 |
| work_type_allowed | yes | 0 | critical | type listed in config |
| source_presence_valid | yes | 0 | critical | known merge status |
| university_id_unique_and_ror | yes | 0 | critical | unique ROR ID |
| university_group_allowed | yes | 0 | critical | four values |
| work_university_pair_unique | yes | 0 | critical | a work counts once per university |
| work_university_foreign_keys | yes | 0 | critical | both keys exist |
| work_country_valid | yes | 0 | critical | unique two-letter country source code on an existing work, supports XK, excludes EG |
| work_topic_valid | yes | 0 | critical | configured topics only |
| row_counts_reconcile | yes | 0 | critical | raw = accepted + rejected at every step |
| statistics_recompute | yes | 0 | critical | published statistics equal a fresh computation from the link tables |
| lineage_complete_and_resolvable | yes | 0 | critical | every final row points to an existing raw record |
| data_dictionary_complete | yes | 0 | critical | every published column is described |
| six_figures_exist | yes | 0 | critical | figures 01..06 were generated |
| source_refs_present | yes | 0 | critical | every work lists its raw source records |
| collection_runs_complete | yes | 0 | warning | warning: partial collection must be stated in the README |
| groups_detected_on_wikipedia | yes | 0 | warning | warning: headings gave at least one group |
| real_data | yes | 0 | warning | warning: synthetic test data is never a research release |

Critical failures: none.
