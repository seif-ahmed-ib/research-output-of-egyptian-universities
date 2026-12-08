# M4 Missing-Value, Invalid-Value and Cleaning Policy

Status: implementation of the working proposal, for team review. Decisions marked **TEAM** are not final.
Raw files are never edited. Every changed value is listed in `reports/row_change_log.csv`; every excluded
record in `data/rejected/`. Examples marked *fixture* come from synthetic data (`demo/member4/`), not research data.

## Global rules
- **Missing** = empty CSV cell (or a null). **Invalid** = a value present but violating the rule. They are counted separately.
- Missing numbers are never replaced by 0. `Unknown` is used only as a category value (university group), never for a missing number.
- A missing CSV cell is written as an empty cell. Text such as `nan`, `None` or `NA` is not treated as missing; it is read as text and then checked by the field rule.
- Nested cells: valid JSON with sorted keys and compact separators. An empty array `[]` means known-empty; an empty cell means unavailable.
- Blank (whitespace-only) text is treated as missing and logged as `blank cell set to null`.
- Nothing is dropped only because abstract, publisher, citation or DOI is absent.

## Universities (Wikipedia occurrences and M1 ROR candidates)

| Field | Type | Nullable | Detection | Action | Reason | Example | Decision |
|---|---|---|---|---|---|---|---|
| `name` (Wikipedia) | text | no (occurrence with blank name is rejected) | blank | rejected, reason `missing_name` | a name is needed to match | none in current data | — |
| `raw_ref` (Wikipedia) | JSON object | no | not file+locator | ValueError (M3 contract breach) | occurrence identity | `table2/row11` (*real*: Helwan National University) | — |
| `founding_year` (Wikipedia) | integer | yes | not 4 digits or outside 1800–2100 | null + row_change_log event | no invented year | `Al-Azhar University`: missing → null (*real*) | — |
| `group` (Wikipedia) | Public/Private/National/Unknown | no | missing or other value | `Unknown` + event (missing→Unknown is a category, not a number) | category, not guessed | Al-Azhar → Public (*real*) | — |
| `ror_id` (matching) | string | yes | — | filled only for `accepted`; empty otherwise | an unreviewed id must not be joined | ambiguous fuzzy rows keep it empty (*real*) | — |
| `match_method` | enum | no | — | exact, normalized_exact, alias, acronym, fuzzy, manual, unmatched | records how | — | — |
| `score`, `score_margin` | 0–100 | yes | — | set for deterministic matches (100) and fuzzy suggestions only | a manual review has no score | Banha → 93.75 (*real*) | — |
| `review_decision` | enum | yes | — | empty unless a reviewed decision file row exists | keeps human action separate from status | — | — |
| `name_ar`, `name_en` (ROR) | text | yes | empty in ROR | null; never translated | no invented names | Assiut: name_en null, name_ar kept (*real*) | — |
| `founding_year` (cleaned) | integer | yes | several accepted Wikipedia rows disagree | null + conflict row (`university_consolidation_conflicts.csv`) | not chosen silently | none in current data | TEAM: which source wins |
| `university_group` (cleaned) | enum | no | several accepted rows disagree | Unknown + conflict row | not chosen silently | none in current data | TEAM |
| ROR without any Wikipedia match | — | — | — | kept, group Unknown, year null | M1 scope is retained | 72 candidates → 72 rows (*real*) | — |
| Wikipedia row with no ROR match | — | — | — | status `unmatched`; kept in matching table; no ID | no fake ROR ID | 39 rows (*real*) | — |
| Wikipedia row matching an M1 `excluded` organisation | — | — | — | status `rejected`, reason `excluded_by_m1_scope`; rejected file and event | respects M1 scope | Military Technical College (*real*) | — |
| Wikipedia row matching an M1 `needs_review` organisation by exact/alias/acronym | — | — | — | status `ambiguous`; never accepted | M1 must decide the entity | — (no current row hits one) | TEAM |
| Fuzzy candidate that is `needs_review` | — | — | — | `unmatched` if below threshold; shown in candidates report | suggestions must clear the threshold first | Zewail City: closest 77.65, unmatched (*real*) | TEAM |

## Works (OpenAlex and Crossref occurrences; run only when M2 extracts exist)

| Field | Type | Nullable | Detection | Action | Reason | Example | Decision |
|---|---|---|---|---|---|---|---|
| `source` | enum | no | differs from the file's source | rejected, `source_label_mismatch` (or `missing_source_label`) | a mismatch is a documented error, never overwritten | *fixture*: crossref row in openalex file | — |
| `source_id` | string | no in cleaned | missing or blank | rejected, `missing_source_id`; never invented | PK component | *fixture*: blank id | — |
| `raw_ref` | JSON object (file, locator) | no | not valid file+locator | rejected, `invalid_raw_ref` | occurrence identity | — | — |
| `doi` | string | yes | blank → null; malformed → null (or reject) | normalize: strip, remove doi.org/doi: prefix, lowercase; regex `10\.[0-9]{4,9}/\S+` | syntax only; no network check | `https://doi.org/10.5555/ABC` → `10.5555/abc` (*fixture*); `10.5555/bad doi` → null (*fixture*) | TEAM: null vs reject for malformed |
| `doi` null vs null | — | yes | — | never grouped | missing DOI is not evidence of a duplicate | *fixture* | — |
| `title`, `work_type`, `publisher` | text | yes | blank | null | nothing invented, no translation | — | — |
| `raw_date` | text as written | yes | blank | null; kept as written (not parsed) | M5 owns date parsing and precision | `2022-03-01` (*fixture*) | TEAM: confirm JSON-encoded vs plain text |
| `authorships`, `institutions`, `countries`, `topics` | JSON | yes | invalid JSON | null + event; canonical form otherwise | keeps known-empty `[]` distinct from missing | `{broken` → null (*fixture*) | — |
| `abstract_inverted_index` | JSON | yes | invalid JSON | null + event | reconstruction belongs to M3 | — | — |
| `citation_count` | integer ≥ 0 | yes | not digits only (`2.5`, `5.0`, `-1`, text) | null + event; zero is kept as zero | no zero substitute; OpenAlex and Crossref definitions differ and are never summed | `2.5` → null (*fixture*) | — |
| duplicate `raw_ref` | — | — | identical occurrence | removed, rejected `duplicate_occurrence_raw_ref` | same record loaded twice | — | — |
| duplicate `source_id` | — | — | same id, same source | survivor = most non-missing fields, then smallest canonical raw_ref; others rejected `duplicate_source_id` with survivor pointer; affiliations kept in `*_duplicate_affiliation_handoff.csv` | deterministic and input-order independent | `W001` r2 → survivor r1 (*fixture*) | TEAM: affiliation union rule with M2 |
| same `source_id`, conflicting DOI or title | — | — | identity conflict | **all** occurrences quarantined, `conflicting_duplicate_source_id`; listed in `works_dedup_conflicts.csv` | do not merge uncertain identity | — | TEAM decision |
| same non-null DOI, different source_id, same source | — | — | DOI repeated within source | merged like above with `duplicate_doi_within_source`; if normalized titles differ, quarantined `conflicting_duplicate_doi_within_source` | DOI must be unique in cleaned output | `W005`/`W006` (*fixture*): titles differ → quarantined | TEAM |
| Cross-source (OpenAlex vs Crossref) | — | — | — | not done here | M2 owns integration | — | — |

## Reconciliation and counts
- Per source: extracted occurrences = retained + rejected (each occurrence counted once). Checked by `reconciles_extracted_eq_retained_plus_rejected` in `cleaning_stats.csv`.
- Malformed records dropped by M2 before extraction are reported separately (`--pre-rejected`), not added to the equation.
- Stats are long form `source,column,metric,stage,value,denominator`. Percentages are count ÷ denominator × 100, with the denominator stated. A denominator that is unavailable gives a null value, never 0.
- The median, minimum and maximum of citation counts use valid values only; the denominator is the number of valid values.
