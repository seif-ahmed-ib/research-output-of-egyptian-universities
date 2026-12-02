# Project 23 - Data Contracts

## Status
Revised draft for team review following independent review (DC-01–DC-24). Detailed proposal based on Team Plan V2 (pp. 2–12) and official course pack (pp. 1–3, 26). Not approved; no real source schema or data has been tested. Existing folder structure and responsibilities remain unchanged.

## 1. General Standards

- Python version: 3.11.x (locally tested team convention, not an instructor requirement); CSV UTF-8; snake_case; relative paths from project root.
- Missing values: empty CSV fields representing null. Unknown is reserved for unknown categories. Never replace missing numbers with zero.
- Nested values: valid JSON inside CSV cells. Empty lists mean known empty; an empty CSV cell means unavailable; do not use JSON literal null as a second missing-value encoding.
- Retrieval and logging timestamps: UTC. Preserve original publication date and precision; do not invent days or times.
- Never modify raw data. Intermediate outputs belong in data/interim; rejected records in data/rejected. Only M6 publishes approved final datasets.
- Never commit API keys or credentials, including in manifest source_url, notes, logs or raw references. Redact secrets from request metadata. Use feature branches and pull requests.
- Proposed conventions: string identifiers, nullable pandas Int64 integers, JSON arrays/objects, ISO 8601 UTC timestamps. In schemas below, `?` means nullable; all other columns are required and non-null. Required columns must exist even when their values are nullable. PK = primary key; FK = foreign key. Types and additions not explicit in V2 require review.

## 2. Shared Identifiers

- ror_id: original ROR organization identifier.
- university_id: unified university identifier, equal to ror_id for approved universities.
- source: original data source; proposed lowercase values ror, wikipedia, openalex, crossref.
- source_id: stable identifier within source. Proposed OpenAlex work ID or Crossref identifier exactly as delivered where available (do not change source_id during DOI cleaning); records without a usable identifier require a documented rejection or agreed stable source identity.
- work_id: unified reproducible research work identifier. Generation algorithm pending team approval; DOI-based ID with source fallback and stable mapping across later DOI discovery is a proposal, not an adopted algorithm.
- doi: normalized Digital Object Identifier; nullable; non-null values unique in integrated/final works. Never match missing DOIs to each other. M4 owns normalization: remove DOI URL/prefix and surrounding whitespace, lowercase, then validate syntax. Internal malformed whitespace and regex policy require sample review. Syntax validation does not prove registration.
- raw_ref: proposed canonical JSON object with `file` (project-relative path matching manifest), `locator` (record location such as JSON pointer or HTML table/row), and source record identity when available. Multiple raw references use a JSON array of these objects. Use sorted keys, compact separators, UTF-8 and stable project-relative paths; identity is file + locator, not mutable metadata. M1 supplies the shared serializer with M6 review. Arrays contain canonical objects; use individual references for occurrence keys. No secret URL parameters.

## 3. File Ownership and Handoffs

| Producer | Output (paths in section 4) | Consumers / prerequisites |
|---|---|---|
| M1 | ROR organizations, reviewed universities, manifest, source evaluation, quality report | M2/M4 use university list; M2/M3 use snapshot helpers; M1 receives extracted and cleaned tables for final profiling |
| M2 | OpenAlex/Crossref extracted works | M1/M3/M4; depends on M1 university list |
| M3 | Wikipedia universities, normalization helper | M4/M1; can start independently |
| M3 | Reconstructed abstracts and research topics | M5; starts with M2 source records, before unified IDs |
| M4 | Cleaned source works, cleaned universities, university matching, rejects and cleaning reports | M2/M5/M6; depends on M1/M2/M3 |
| M2 | Integrated works, source work mapping, unmatched universities and integration report | M3/M5/M6; after M4 cleaning |
| M5 | Work-university links and other transformed tables | M3 uses links with M2 mapping; M6 validates; M5 consumes M3 text without waiting for final aggregation |
| M3 | University top terms and topic statistics | M5/M6; after work mapping and university links; exact university-topic stats artifact pending agreement |
| M5 | Aggregate tables, figures and notes | M6; after M3 aggregation and M1/M4 quality statistics |
| M6 | Validation, reconciliation, lineage, dictionary, final datasets | Team and instructor; after all critical checks pass |

## 4. Data Schemas (proposed details)

Paths are exact relative paths from V2 except explicitly noted proposals. Use *_id names consistently; group in Wiki/stats corresponds to university_group in the university table. In schema notation raw_ref:json denotes serialized canonical JSON; a single occurrence is an object, a collection is an array. Schemas are internal exchange formats, not assertions about external API fields. All stages retain traceability. Validate source samples before freezing. Empty valid outputs retain headers.

### 4.1 M1 - Files and Profiling

**data/raw/MANIFEST.csv** — one row per immutable snapshot; PK `file`; owner M1 coordinates entries from M2/M3; M6 verifies.

`file:str, source_url:str, retrieved_at_utc:datetime, sha256:str, rows:int?, notes:str?`

`rows` counts source records, not output rows; document counting convention per format. SHA256 is 64 hex characters; file path unique; never hash a rewritten raw snapshot.

**data/interim/ror_egyptian_organizations.csv** — one ROR organization; PK `ror_id`; M1 -> M4/M2 as needed.

`ror_id:str, name_ar:str?, name_en:str?, aliases:json?, acronyms:json?, former_names:json?, country_code:str, organization_type:json?, relationships:json?, raw_ref:json`

Country EG; retain all name variants and typed relationships, including parent/child. Proposed organization_type JSON list to avoid losing multiple types; verify actual ROR schema. No invented translations.

**data/interim/ror_universities.csv** — same schema; PK `ror_id`; FK to ROR organizations; M1 -> M2/M4. Only reviewed university candidates accepted into the list; M1 documents candidate inclusion/exclusion and reasons by ROR ID in source_evaluation.md (proposed mechanism); do not automatically promote every education organization or child center.

### 4.2 M2 - Extracted works

**data/interim/openalex_works.csv** and **data/interim/crossref_works.csv** — one extracted record occurrence; M2 -> M1/M3/M4. Logical source key `(source, source_id)` may repeat before dedup; occurrence key `raw_ref` (file + locator) must be unique.

`source:str, source_id:str?, doi:str?, title:str?, raw_date:json?, work_type:str?, authorships:json?, institutions:json?, countries:json?, abstract_inverted_index:json?, citation_count:int?, topics:json?, publisher:str?, raw_ref:json`

Preserve source date shapes in JSON, including strings and nested date-parts. Proposed nested institution shape: source institution ID, ROR ID, name, country code where available; authorships retain author-to-institution relationships. Preserve unmapped affiliations. Countries are source-derived codes only; topics are source-native, not keyword labels. Citation definitions differ by source; never sum them. Verify nested shapes and field availability with real samples. Missing source_id in extracted data must be resolved or rejected before cleaned output.

### 4.3 M3 - Scraping and Text

**data/interim/wikipedia_universities.csv** — one extracted university occurrence; M3 -> M4/M1. V2 columns plus proposed `raw_ref` for lineage; occurrence key raw_ref, not name alone.

`name:str, founding_year:int?, group:str, section:str, source_url:str, raw_ref:json`

Group from section heading; Public/Private/National/Unknown. Preserve original name. Invalid founding year retained in raw and logged; missing is null.

**data/interim/reconstructed_abstracts.csv** — one extracted occurrence with attempted reconstruction; PK `raw_ref`; M3 -> M5/M6, uses M2 extracts. Process independently of M4; nullable source_id and repeated IDs are allowed at this stage; join later by individual raw_ref in M2 mapping arrays.

`source:str, source_id:str?, abstract:str?, status:str, raw_ref:json`

Proposed status rules: missing = absent/empty index (null text); invalid = negative/noninteger or conflicting positions (null text); partial = gaps in otherwise valid positions (observed words only, ordered; no invented words); complete = contiguous positions starting at zero, including repeated words at distinct positions and unordered input (sort positions). Verify Crossref text availability; do not assume inverted indexes there. Choose one abstract per work after mapping: proposed preference complete over partial, then approved source priority and stable raw_ref tie-break; log conflicts. M3 owns the selection logic, M5 consumes it.

**data/interim/research_topics.csv** — one extracted occurrence and keyword topic; PK `(raw_ref, topic)`; M3 -> M5.

`source:str, source_id:str?, topic:str, raw_ref:json`

Multi-label tags from agreed keyword lists: proposed labels Medicine, Engineering, Computer, Agriculture, Chemistry, Physics, Education, Environment, Economics, Unknown. Unknown is exclusive when no category matches. Proposed input title and selected observed abstract, subject to M3/M5 approval; distinguish missing abstract via reconstruction status. Source-native topics remain separate in extracted/integrated works. Only accepted source records contribute after mapping.

**data/interim/university_top_terms.csv** — one university and term; PK `(university_id, term)`; FK university_id to cleaned universities; M3 -> M5/M6.

`university_id:str, term:str, frequency:int`

M3 joins source_work_mapping and work_university, chooses one approved abstract per work, and counts term frequency (proposed): repeated tokens within an abstract count, but each work abstract enters a university corpus only once. Frequency positive. Top-N, stopwords and topic aggregation details pending. M5 consumes this table without overwriting it.

### 4.4 M4 - Cleaning

**data/interim/cleaned_openalex_works.csv**, **data/interim/cleaned_crossref_works.csv** — same columns as extracted works; source_id now required; PK `(source, source_id)`; non-null DOI unique within each source after dedup; M4 -> M2/M5. Preserve raw references and affiliations of contributing duplicates via change log and mapping handoff. Proposed nullable DOI; malformed DOI retained in raw and logged, then null or reject per approved policy. Citation counts nonnegative or null. Preserve raw_date for M5.

**data/interim/cleaned_universities.csv** — one reviewed university; PK `university_id`, unique `ror_id`; FK ror_id to ROR list; M4 -> M2/M5/M6.

`university_id:str, ror_id:str, name_ar:str?, name_en:str?, founding_year:int?, university_group:str, country_code:str, raw_ref:json`

Proposed raw_ref array for ROR/Wikipedia evidence. Group allowed Public/Private/National/Unknown; EG. Preserve original ROR names; unknown names not fabricated. Retain universities without Wiki matches. Wiki-only cases without ROR remain documented, not given invented ROR IDs.

**data/interim/university_matching.csv** — one reviewed Wikipedia occurrence; PK `raw_ref`; M4 -> M2/M5/M6.

`name:str, normalized_name:str, ror_id:str?, match_method:str, score:float?, status:str, review_notes:str?, raw_ref:json, score_margin:float?, review_decision:str?`

Proposed method values exact, normalized_exact, alias, acronym, fuzzy, manual, unmatched; status accepted, ambiguous, unmatched, rejected. Accepted ror_id must exist in ROR universities. Score/margin 0–100 where applicable. Multiple Wiki rows may map to one ROR record; consolidation rule pending MATCH_RULES; proposed retain official ROR names and flag conflicting Wiki group/year for review rather than silently select. Reuse reviewed matches by normalized name + source URL with revalidation of candidate ROR ID; preserve snapshot raw_ref separately. Status describes outcome, method describes how, review_decision records human action; avoid contradictory combinations. Review uncertain cases; thresholds 90/5 remain provisional.

**data/interim/cleaned_works.csv** — optional post-merge cleaning only if M2/M4 agree; same unified work key as integrated works; schema must be agreed before use. Not a replacement for per-source cleaned files.

**data/rejected/rejected_works.csv**, **data/rejected/rejected_universities.csv** — M4 -> M6; one rejected occurrence per rejection disposition; proposed key `(source, raw_ref)`; base V2 columns:

`source:str, record_id:str?, raw_ref:json, step:str, reject_reason:str`

Preserve the dropped row in the rejected CSV (original extracted columns in proposed record_payload JSON plus raw_ref). Every excluded duplicate is rejected with a reason and survivor reference in row_change_log, and still mapped if it contributed to an accepted work. Genuinely rejected records have no fabricated final ID. M4 owns rejected files; M5 supplies invalid-date rejection evidence through the agreed interface; M4 rejection writer combines dispositions without overwriting earlier entries.

**reports/cleaning_changelog.csv** — M4 -> M6; one rule/column execution; proposed key `(step,column,rule)` within one run.

`step:str, column:str, rule:str, rows_affected:int, before_example:str?, after_example:str?`

**reports/row_change_log.csv** — M4 -> M2/M6; one change event; proposed PK `change_id` and ordered step index; preserves all affected raw occurrence identities and dedup survivor identity.

`change_id:str, step_index:int, source:str, source_id:str?, raw_ref:json, step:str, column:str?, before_value:json?, after_value:json?, reason:str, survivor_source_id:str?, survivor_raw_ref:json?`

Treat row_change_log as a stable tested data interface consumed by M2; do not reformat its schema without approval. Dedup survivor must be resolvable in cleaned tables or subsequent disposition; include affiliation preservation decisions. Before/after values encode actual values, not invented examples.

**reports/cleaning_stats.csv** — M4 -> M1/M5/M6; proposed long schema, one source/column/metric/stage; PK `(source,column,metric,stage)`.

`source:str, column:str, metric:str, stage:str, value:float?, denominator:int?`

Stage before/after; metric definitions and denominators documented; include missingness, duplicates, invalids, rejected counts. Numeric distributions for plots can be recomputed from paired extracted/cleaned data using same source and definition.

### 4.5 M2 - Integration

**data/interim/integrated_works.csv** — one unified work; PK work_id; unique non-null DOI; M2 -> M3/M5/M6; cleaned inputs only.

`work_id:str, doi:str?, title:str?, raw_date:json?, work_type:str?, authorships:json?, institutions:json?, countries:json?, abstract_inverted_index:json?, citation_count:int?, topics:json?, publisher:str?, source_presence:str, source_refs:json, field_sources:json`

Proposed source_presence values both, openalex_only, crossref_only refer to observed collections, not global coverage. Preserve field-level source choice and all contributing affiliations (with resolved ROR IDs or explicit unresolved status). M2 owns cross-source and institution resolution; M5 explodes resolved affiliations into links. No null DOI joins; inspect cardinality and row counts before/after. Priority pending team approval. `source_refs` array includes contributing raw_ref entries; `field_sources` maps selected field to source and source identity. Citation source must be retained. Proposed final count definition OpenAlex only (null if absent), pending SOURCE_PRIORITY; never mix sources in Figure 05, which uses one source before/after. Source-native topics must not be mixed with keyword tags.

**data/interim/source_work_mapping.csv** — M2 -> M3/M5/M6; V2 exact columns:

`source:str, source_id:str, work_id:str, raw_ref:json`

PK `(source, source_id)`; FK work_id to integrated works. Proposed raw_ref array preserves all contributing occurrences of the same logical source record; M3/M5 expand arrays to join occurrence-level text by raw_ref. Each contributing raw_ref maps to exactly one work_id; preserve original source_id even when DOI is normalized. Distinct source IDs merged as duplicates map to the same work_id. Truly rejected records without accepted work are excluded; reconcile via rejected and row_change_log.

**data/interim/unmatched_universities.csv** — M2 -> M4/M5/M6; proposed one unresolved affiliation occurrence; key `(work_id, source, raw_ref, affiliation_locator)`.

`work_id:str, source:str, source_id:str?, raw_ref:json, affiliation_locator:str, institution_id:str?, institution_name:str?, ror_id:str?, country_code:str?, reason:str`

Do not silently map child centers or unresolved affiliations. Proposed scope: unresolved Egyptian or unknown-country affiliations only; report known foreign affiliations separately as aggregate counts, Wiki unmatched via university_matching, ROR universities with no linked works in integration_report with coverage caveat. Proposed reasons missing_id, unmapped_id, ambiguous_match, child_pending, unknown_country. Parent/child policy pending M1/M2/M4; no automatic promotion. No fake university_id.

### 4.6 M5 - Dates and Transformation

M5 owns parsed dates and assembly of publication-ready works. Proposed explicit function interface in existing src/transformation.py: prepare_works(integrated_works, source_work_mapping, reconstructed_abstracts, config) returns candidate works using the final works schema and invalid-year rejection evidence. M3 owns abstract selection helper; M5 calls it and dates.py; M4 owns rejection writer. M5 builds links/stats only from eligible candidate works; M6 orchestrates, validates and copies the candidate, not transforms it. Interface signature and optional persisted interim artifact require team approval; no new path adopted. Invalid/missing years must be resolved from evidence or rejected before link/stat generation; rejected raw occurrences and work-level disposition recorded separately to avoid double-counting.

**data/interim/work_university.csv** — one accepted work/university link; PK `(work_id, university_id)`; FKs to eligible candidate works (subset of integrated works) and cleaned universities; M5 -> M3/M6.

`work_id:str, university_id:str`

Use resolved IDs from M2; full counting; one pair regardless of number of authors.

**data/interim/work_country.csv** — one work/foreign-country link; PK `(work_id,country_code)`; FK work_id; M5 -> M6.

`work_id:str, country_code:str`

Country codes proposed ISO alpha-2 uppercase; exclude EG; unknown affiliations reported separately, not fabricated as country. Proposed eligibility: count only works with Egyptian university linkage for collaboration statistics; report missing affiliations in integration_report.md. Confirm final scope with team.

**data/interim/work_topic.csv** — one work/keyword-topic link; PK `(work_id,topic)`; FK work_id; M5 -> M3/M6.

`work_id:str, topic:str`

Use M3 tags via mapping, resolve conflicting source labels with agreed policy; source-native topics remain separate.

**data/interim/university_yearly_stats.csv** — one university/year; PK `(university_id,publication_year)`; FK university_id; M5 -> M6.

`university_id:str, publication_year:int, works:int`

Count unique linked works. Proposed coverage rule: emit every university/year with confirmed coverage within the agreed window, including true zero; omit unknown-coverage years and document them in integration_report; chart missing years as gaps, not zero. Select same top six universities across the period.

**data/interim/country_collaboration_stats.csv** — one foreign country; PK country_code; M5 -> M6.

`country_code:str, works:int`

Count distinct eligible works per country; top 15 sorted for chart; no EG.

**data/interim/university_group_stats.csv** — one group; PK group; M5 -> M6.

`group:str, works:int`

Proposed count distinct works within each group; work can appear in multiple groups; alternative counting of work/university links requires explicit approval. Unknown separate. No silent mixing of measures.

### 4.7 M6 - Final publishing

**data/final/works.csv** — one work, PK work_id; unique non-null DOI. Proposed detailed schema based on V2 final fields:

`work_id:str, doi:str?, title:str?, publication_date:str?, publication_year:int, date_precision:str, work_type:str?, abstract:str?, citation_count:int?, source_presence:str, source_refs:json, field_sources:json, topics:json?`

M6 publishes the candidate works returned by M5 after validation; M6 does not parse dates or select text. Publication date uses YYYY, YYYY-MM or YYYY-MM-DD matching precision year/month/day; no fabricated time. Year 1950 to current year and agreed collection window; invalid/missing year resolved or rejected before publication. Preserve original date via lineage/source references. Topics here source-native only; keyword tags in work_topic. Decide scope for works with unresolved/no Egyptian university before publication; never silently drop them.

**data/final/universities.csv** — approved cleaned_universities schema; PK university_id; M6 publishes, M4 owns cleaning.

**data/final/work_university.csv**, **work_country.csv**, **work_topic.csv**, **university_yearly_stats.csv**, **country_collaboration_stats.csv**, **university_group_stats.csv**, **university_top_terms.csv** (all under data/final) — same schema and keys as corresponding approved interim tables; M6 publishes; all FKs reference final datasets. Do not publish failed validation outputs.

**data/final/data_dictionary.csv** — one published table/column; PK `(table_name,column_name)`; M6 with all owners; V2 columns:

`table_name:str, column_name:str, description:str, data_type:str, nullable:bool, allowed_values:str?, example:str?, source:str, is_primary_key:bool, is_foreign_key:bool, transformation_rule:str?`

Mark every component of composite keys. Examples clearly illustrative or derived from actual data. Include all published fields; document FK targets and units in description/transformation rule.

**data/final/row_lineage.csv** — proposed one final row to one raw occurrence relationship; M6 with all owners; PK `(table_name,row_key,source,raw_ref)`.

`table_name:str, row_key:json, source:str, source_id:str?, raw_ref:json, doi:str?, ror_id:str?, change_ids:json, integration_rule:str?, field_names:json?`

row_key is canonical JSON of final PK fields. Entity/link rows retain exact contributing raw occurrences and change IDs. Proposed aggregate traceability uses deterministic derivation rules and reproducible contributing key sets from the entity/link tables rather than duplicated raw rows; every aggregate row must remain traceable on demand. Record M2 integration and M5 date/explode/aggregation steps in integration_rule (ordered step identifiers), with M3 text steps where relevant. Ensure every final data row traceable; dictionary/lineage metadata itself need not recurse. For unchanged source data, change_ids may be empty list. Confirm storage feasibility and canonical JSON rules before implementation.

**reports/row_count_reconciliation.csv** — M6 -> team; proposed one dataset/stage/metric per run; PK `(dataset,stage,metric)`.

`dataset:str, stage:str, metric:str, count:int, notes:str?`

Per source: raw occurrence counts = accepted occurrences + rejected occurrences (including removed duplicates); account for filters and rejects. Separately reconcile source-to-work mapping, both/left/right merges, and expanded unique links. Do not equate raw records directly to final unique works or link counts across many-to-many transformations.

### 4.8 Non-CSV deliverables and interfaces

| Path | Owner | Required content / handoff |
|---|---|---|
| data/raw/ror/, openalex/, crossref/, wikipedia/ | M1/M2/M3 respectively | Untouched dated snapshots, manifest entries, cached HTML; M6 verifies offline |
| reports/source_evaluation.md | M1 | Reliability, readability, cleanliness, longevity per source; equivalent alternative if unavailable |
| reports/data_quality_report.md | M1 | Actual missingness, duplicates, ranges, distributions, profiling plots; before/after inputs from M4 |
| reports/missing_value_policy.md | M4 | Per-field missing and rejection rules, reviewed matches |
| reports/integration_report.md | M2 | Keys, expected/actual cardinality, row counts, match counts/rates, unmatched and inflation; Crossref scope |
| reports/validation_report.md | M6 | Each check name, passed, failing_rows, reason; at least eight; no publishing on critical failure |
| reports/figures/01.png through 06.png | M5 | Six required pandas plots from computed outputs, titles, labels, units, sorted categories |
| reports/visualization_notes.md | M5 | 1–2 actual findings per figure |
| logs/pipeline.log | M6 with all modules | UTC level, module, stage, message, counts, retries, failures, start/end |
| schedule.md | M6 | cron or Task Scheduler, retries, safe refresh and retained prior release |
| README.md | M6 with team | Official 2–3 page final sections; actual results only after execution |

## 5. Handoff Rules

- Deliver files using approved paths, headers, types, key constraints and nullable rules. Preserve raw references and original IDs. Test before handoff, report missing values and rejected records.
- M1 and M3 can begin source extraction independently. M2 collects after M1 list, M3 text and M4 cleaning proceed in parallel, M2 merges cleaned data, M5 builds links, M3 aggregates, M5 finishes figures, M6 validates/publishes.
- Every merge checks key cardinality, input/output counts and unmatched records. Do not join null DOI values. Do not invent missing facts or count unknown coverage as zero.
- M1 coordinates manifest updates. Large raw data strategy pending M1/M6; keep full reproducible snapshots accessible for defense. Do not commit secrets.
- Shared schema changes require producer and consumer agreement and M6 review via PR. Test small synthetic fixtures separately under demo/; never present them as research findings.

## 6. Open Decisions and Review Gate

| Decision | Owner(s) | Status |
|---|---|---|
| Team number and instructor parameter | M6/team/instructor | Pending |
| Publication date range and work types | M2/M5/M6/team | Pending |
| Contact email and credentials | M2/M3/M6 | Pending; secrets outside Git |
| ROR version | M1 | Pending source samples |
| Real API/HTML shapes | M2/M3 | Pending source samples |
| Crossref independent collection vs DOI lookup | M2 | Pending; lookup cannot establish independent coverage or Crossref-only count |
| work_id algorithm and normalization | M2/M4/M6 | Pending |
| Source priority, citation, abstract and date definitions | M2/M3/M4/M5 | Pending |
| Fuzzy thresholds and manual review | M1/M3/M4 | Pending sample tests |
| Nested JSON shapes, raw_ref encoding, mapping and duplicate lineage | M1/M2/M3/M4/M6 | Proposed; pending |
| University group counting, keyword lists, top-N and coverage handling | M3/M5/team | Pending |
| Dated work handoff and university-topic aggregation format | M3/M5/M6/M2 | Pending; V2 does not name every interface |
| Raw storage | M1/M6 | Pending |
| Final scope, reconciliation and lineage feasibility | M2/M4/M5/M6/team | Pending |
| Parent/child and unresolved affiliation policy | M1/M2/M4 | Pending |
| University candidate audit and review reuse | M1/M3/M4 | Pending |
| Final contracts approval | All six | Pending independent review, real samples and team agreement |

Decision log: Preserve V2 paths, roles and publication ownership. Detailed types, new columns, enums, keys for reports, and JSON structures above are proposals, not requirements imposed by instructor. No real data, code tests or repository modifications were performed to create this draft. Review against actual source records before marking approved.

## 7. Review acceptance gates (proposed)

- M6 checks required headers/types, non-null PK, unique work IDs, valid and unique present DOI, publication year bounds, unique university IDs, unique link pairs, FK integrity, nonnegative citations, allowed groups, foreign country codes excluding EG, manifest hashes, reconciliation and aggregate recomputation. Proposed all are critical where applicable; report name (string), passed (boolean), failing_rows (nonnegative integer), reason (string). No execution or pass results are claimed.
- University names: at least one observed official name proposed; missing second language reported, never invented. Founding year bounds pending M4/M5; statistics counts nonnegative. Totals across groups/universities/countries are not necessarily unique-work totals.
- Official specific deliverables: src/abstract_rebuilder.py; data/interim/university_matching.csv; data/final/works.csv; data/final/work_university.csv.
- Extra final provenance columns remain proposed; remove only after confirming traceability via lineage and mapping.
- Before approval, test real source shapes, canonical refs, duplicate mapping and rejection counts, text statuses, date interface and coverage; obtain all six members approval.
