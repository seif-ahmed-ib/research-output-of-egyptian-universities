# Member 4 Handoff — Cleaning, Deduplication and University Matching

Branch target: `feature/member4-cleaning`. Scope: M4 only. This package does not change raw files, `config.yaml`, contracts, M1/M3 code, `src/pipeline.py` or any final data.

## 1. What is delivered
- `src/cleaning.py` — callable offline functions (listed in §4).
- `run_member4.py` — one command that validates everything in memory and writes outputs only after all checks pass.
- `tests/test_cleaning.py` — 44 focused tests (behaviour, compatibility, output guard, real-data checks on the Helwan case and the 60/8/39/4 counts).
- `reports/member4_match_decisions.csv` — optional reviewed-decision file; absent means no manual decisions. Nothing has been decided by M4.
- `demo/member4/` — **synthetic** OpenAlex/Crossref fixtures and the output they produce (provenance: synthetic, not research data).
- `reports/missing_value_policy.md` — per-field rules, with real or fixture examples and open **TEAM** decisions.

## 1a. Inputs used by Member 4

From M1 (universities and ROR):
- `data/interim/ror_universities.csv`: the 72 candidate universities. Basis of `cleaned_universities.csv`.
- `data/interim/ror_egyptian_organizations.csv`: the 293-organisation register. The code reads it for each ROR's status (accepted / excluded / needs_review).
- `reports/ror_university_review_round21.csv`: the default register used by the runner (`DEFAULT_REGISTER` in `run_member4.py`).
- `reports/ror_scope_decisions_round21.csv` and `reports/ror_unmatched_universities_round21.csv`: M1 scope evidence. Not confirmed as read by the code; kept as reference.

From M3 (Wikipedia and normalisation):
- `data/interim/wikipedia_universities.csv`: the 111 Wikipedia occurrences matched against the ROR register.
- `src/text_processing.py`: `normalize_name_for_matching`, imported by `src/cleaning.py`. The Plan names `src/scraping.py`; the function is identical in both places in the repository.
- `data/raw/wikipedia/`: two HTML copies. Neither matches the SHA-256 in `MANIFEST.csv`; M3 must reconcile this (see §12).

Shared: `config.yaml` (matching block: threshold and margin).

## 2. Commands (Windows CMD, project folder, `.venv` active)
```cmd
python -m pip install -r requirements.txt
python -m pip check
python -B -m pytest -q -rs -p no:cacheprovider
python run_member4.py
python run_member4.py --only universities
python run_member4.py --works-input-dir data\interim --invalid-doi-action reject
python run_member4.py --works-input-dir demo\member4\fixtures --synthetic-works --output-root demo\member4\output --pre-rejected openalex=0,crossref=0
```
Options: `--input-dir` (default `data/interim`), `--review-register` (default `reports/ror_university_review_round21.csv`), `--decisions` (default `reports/member4_match_decisions.csv`), `--works-input-dir` (where `openalex_works.csv` / `crossref_works.csv` are; default = input dir), `--output-root`, `--staging` (required for any real output folder other than the project root), `--only {all,universities,works}`, `--invalid-doi-action {null,reject}`, `--fuzzy-threshold` / `--fuzzy-margin` (default from `config.yaml` matching block: 90 / 5), `--pre-rejected`, `--synthetic-works` (output must then be under `demo/`, checked by `src/output_guard.py`).

Integrated into the repository's `requirements.txt` (pandas 3.1.1, RapidFuzz 3.14.6, PyYAML 6.0.4, pytest 9.2.0). Python 3.11 is the team convention; the integration run used the default Python here, so re-run on 3.11 before merge.

## 3. Results on the supplied inputs (real ROR and Wikipedia, no M2 extracts)
| Result | Rows |
|---|---:|
| Wikipedia occurrences | 111 |
| accepted (52 exact, 3 normalized, 5 alias; no acronym hits) | 60 |
| ambiguous (8 fuzzy suggestions, none accepted) | 8 |
| unmatched | 39 |
| rejected (M1 scope: Military Technical College, Sadat Academy, Canadian International College, El Shorouk Academy) | 4 |
| M1 candidate universities in `cleaned_universities.csv` | 72 |

Tests: 44 Member 4 tests passed; full repository suite 534 passed, 1 skipped (Windows drive-letter test). Works path: not run on real data (no M2 extract in the package); verified on synthetic fixtures only.

## 4. Actual callable signatures (`src/cleaning.py`)
- `normalize_doi(value) -> (doi | None, "missing" | "valid_syntax" | "invalid_syntax")`
- `normalize_name(value) -> str | None` — delegates to M3's `normalize_name_for_matching`.
- `clean_work_frame(frame, source, *, invalid_doi_action="null", pre_extraction_rejected=None) -> WorkCleaningResult` (fields: `cleaned`, `rejected`, `events`, `handoff`, `conflicts`, `stats`). Raises `ValueError` on bad source, bad policy, missing columns or failed validation.
- `match_universities(wiki, candidates, organizations, register, decisions=None, *, fuzzy_threshold=90, fuzzy_margin=5, top_k=3) -> UniversityMatchResult`
- `build_cleaned_universities(candidates, matching, wiki_meta) -> (cleaned, conflicts)`
- `fuzzy_sensitivity(fuzzy_tops, thresholds, margins) -> DataFrame`
- `read_csv_text(path)` — UTF-8 (BOM-safe), all text, duplicate headers refused.
- `validate_cleaned_works`, `validate_universities`, `validate_matching`, `build_work_stats`.

Name matching uses `src.text_processing.normalize_name_for_matching` (M3's approved normalizer). The plan names `src.scraping`, but that function is in `src/text_processing.py` in the repository; the two were checked to give identical output. Raw references use `src.raw_ref`. Logging uses `src.logging_utils`. Thresholds come from `config.yaml`.

## 5. Outputs (contract paths)
- `data/interim/university_matching.csv` (10 columns), `university_matching_audit.csv` (extra evidence), `cleaned_universities.csv` (8 columns)
- `data/rejected/rejected_universities.csv`; `data/rejected/rejected_works.csv` (only when works run)
- `data/interim/cleaned_openalex_works.csv`, `cleaned_crossref_works.csv` (only when M2 extracts exist)
- `reports/cleaning_changelog.csv`, `row_change_log.csv` (event interface for M2/M6, numbered `M4-0000001…`), `cleaning_stats.csv`
- `reports/university_match_candidates.csv`, `university_matching_review_queue.csv`, `university_fuzzy_sensitivity.csv`, `university_consolidation_conflicts.csv`, `university_matching_summary.md`
- `reports/<source>_duplicate_affiliation_handoff.csv`, `works_dedup_conflicts.csv` (works runs)
- `reports/member4_run_summary.json` (SHA-256 of every input, counts, options, provenance)
- `logs/member4_run.log` (UTC)

## 6. Matching rules as implemented
1. **Stages, in order:** exact (raw official name) → normalized_exact (M3 normalization) → alias/acronym → fuzzy → manual decision → unmatched. The first stage with a hit decides.
2. **Several distinct ROR IDs at one stage** → `ambiguous`, no automatic choice.
3. **Acceptance** only for the 72 M1 candidates whose register status is `accepted`. A hit on an `excluded` organisation → `rejected`. On a `needs_review` one → `ambiguous`.
4. **Fuzzy** = RapidFuzz `fuzz.ratio` on M3-normalized strings, best score per university (not per alias). Margin = best minus the best score of a *different* ROR ID. Above threshold → suggestion only (`ambiguous`, `ror_id` empty, suggested ID in notes and the audit file). Ties are flagged, never auto-resolved.
5. **Manual decisions** (`reports/member4_match_decisions.csv`, keyed by occurrence `raw_ref`) override the automatic result and keep it in the notes. Stale or unsafe rows (unknown occurrence, non-accepted ROR for an accept, ror_id on a reject) stop the run.
6. **Consolidation:** cleaned universities keep every candidate. If several accepted Wikipedia rows disagree on year or group, the value is null or `Unknown` and a conflict row is written.

## 7. Helwan example (real data)
- Wikipedia occurrence: `Helwan National University`, founding 2022, group National, raw_ref `{"file":"data/raw/wikipedia/list_of_universities_in_egypt__20261201T183447Z.html","locator":"table2/row11"}`.
- Result: **unmatched**, `ror_id` empty. Closest eligible name: `Benha National University` (`https://ror.org/01eem7e49`), similarity 86.27, below threshold 90.
- Near miss: ROR `https://ror.org/00h55v928` (Capital University, M1-accepted) carries the alias "Helwan University". Similarity of "Helwan National University" to that alias is 79.07, so it is not suggested and does not appear in the top three in the candidates report.
- Why it stays open: the Wikipedia name describes a separate 2022 national university, and the alias belongs to an older institution. Linking them is a scope decision for M1/M3, not a string match. Recorded for the team; not decided here.

## 8. Ambiguity example (real data)
`Banha University` → suggestion `https://ror.org/03tn5ee41` ("Benha University"), score 93.75, margin 6.25. Ambiguous and not accepted: the spelling could be a variant of the same university, but only a reviewer can confirm it.

## 9. Duplicate example (synthetic, with raw_ref)
In `demo/member4/fixtures/openalex_works.csv`, `W001` occurs at locators `r1` and `r2`. Survivor: `r1` (same completeness, smaller canonical raw_ref). `r2` is rejected as `duplicate_source_id` with its payload, appears in `row_change_log` with `survivor_raw_ref`, and its institutions are preserved in `openalex_duplicate_affiliation_handoff.csv`.

## 10. Corrections made to the previous version
- Fuzzy margin was computed across aliases of the same university; now computed between distinct universities.
- Match stages were not ordered; now fixed and documented.
- `matched_ror_name` could show NaN (`NaN or name` is truthy); fixed.
- Fabricated change events for every unmatched row; now only real assignments and real rejections are logged.
- Hardcoded example IDs in `cleaning_changelog.csv`; examples are now taken from real events.
- Works: `source` silently overwritten; rejected duplicates missing from `rejected`; no conflict detection; no PK, DOI or reconciliation checks; rejected/stats/change-log columns not matching the contract; CSVs read with inferred types. All fixed.
- Runner wrote into an input folder and generated a file with escaped newlines; removed.
- Duplicate normalizer replaced by M3's approved helper.
- Only 5 tests, none on real data; now 44 Member 4 tests, including real-data checks.
- Old `run_pipeline.py` and `run_m2_cleaning.py` replaced by `run_member4.py`.

## 11. Open decisions for the team (not decided by M4)
1. Malformed DOI: null with evidence (default) or reject (`--invalid-doi-action reject`). Threshold and margin (90 / 5) remain provisional; `university_fuzzy_sensitivity.csv` shows the effect.
2. Same `source_id` or same DOI with conflicting identity: quarantine (default) or another rule with M2.
3. Affiliation union for merged duplicates: M2 must review `*_duplicate_affiliation_handoff.csv` before integration.
4. `raw_date`: kept as written (plain text or JSON) for M5; confirm the form with a real sample.
5. Helwan-type cases and the 8 fuzzy suggestions: M1/M3 decision; manual decisions go into the decisions file with a reviewer and date.
6. Consolidation conflicts (none in the current data): which source wins for year or group.
7. Whether M1 `needs_review` organisations (Zewail City, El Asher) should be resolved before the final run.
8. Resolved: inputs are read from `data/interim/` and the M1 register from `reports/`, as in the repository. Input files were checked byte-for-byte against the repository copies.
9. `Unknown` in `cleaned_universities.csv` (`university_group`): 12 of 72 universities have no accepted Wikipedia row to supply a group, so the value is the documented category `Unknown`, not a guess. Their `founding_year` is empty for the same reason. They are cleared only when the team resolves the matching decisions in §11.5.

## 12. Known limitations
- No real OpenAlex or Crossref extract is in the repository yet; field shapes, duplicate patterns and the M2 interface are unverified. Compatibility with M2 is **pending**, not claimed.
- Lineage for M2 is provided as `*_duplicate_affiliation_handoff.csv` and `row_change_log.csv`. Agreement with M2 on how to retrieve all contributing occurrences is pending.
- M1 profiling helper (`scripts/member1/reusable_profile.py`) is not used; the before/after statistics are produced by M4's own `cleaning_stats.csv`.
- Syntax checks prove nothing about DOI registration. No network calls.
- **Excel display of Arabic:** every CSV written by `run_member4.py` is UTF-8 with a BOM (`utf-8-sig`), so Excel on Windows shows Arabic names correctly when the file is opened by double-click. Readers in this package accept the BOM. The team should confirm the BOM convention matches M1's input files (which also carry a BOM).
- Python 3.13 was used for the verification runs. Python 3.11 is the team convention and has not been run yet.
- Nothing here is a final result: `data/final` is written by M6 only.
- **Provenance finding (M3, not M4):** `data/raw/wikipedia/` contains two different copies of the Wikipedia HTML (`list_of_universities_in_egypt.html` and `list_of_universities_in_egypt__20261201T183447Z.html`). Neither matches the SHA-256 in `MANIFEST.csv` (`b919aaf4…`). The 111 occurrences cite the timestamped copy, which is not in the manifest. M3 must reconcile this before M4 outputs are treated as verified.

## 13. رسالة التسليم لقائد الفريق (جاهزة للنسخ)
- **Completed:** cleaning engine (`src/cleaning.py`), matching engine, runner (`run_member4.py`), synthetic demo, missing-value policy, handoff, 44 offline tests. Real works run waits for M2 extracts.
- **Commit / PR:** committed locally on `feature/member4-cleaning` (`6459d8b` code, tests, docs and demo; `71c5b35` generated outputs). **Not pushed**: pushing waits for the team's go-ahead. PR to `main` opened by M4 after the team's first review. No force push, no self-merge.
- **Actual commands:** see §2. Tests: 44 Member 4 tests passed; full suite 534 passed, 1 skipped (`python -B -m pytest -q -rs -p no:cacheprovider`).
- **Input scope and provenance:** real ROR candidate list (72), M1 register (293), Wikipedia occurrences (111). Works inputs: none supplied. Synthetic fixtures are labelled SYNTHETIC in `demo/member4/`.
- **Accepted / rejected / ambiguous / unmatched:** 60 / 4 / 8 / 39 (Wikipedia occurrences); 72 cleaned universities.
- **Ambiguous matches:** 8 fuzzy suggestions (Banha → https://ror.org/03tn5ee41 and others) listed in `reports/university_matching_review_queue.csv`.
- **Remaining decisions:** §11 above (malformed DOI policy, threshold 90/margin 5, conflict quarantine, affiliation union with M2, `raw_date` form, needs_review entities).
- **Known limitations:** §12 above. Compatibility with M2 is pending real samples. `config.yaml`, `src/logging_utils.py`, `src/scraping.py` and `src/raw_ref.py` are present in the repository and used by the runner.
- **Callable signatures:** §4 above.

## 14. V3 targeted corrections (PR #10)

Scope: the six independent-review findings only. Interfaces, file names, schemas, the 14 work columns, the ten-column matching and eight-column cleaned-universities contracts are unchanged. Nothing was committed by the tool; the author commits from a normal terminal.

| ID | Finding | Correction | Test | Affected code |
|---|---|---|---|---|
| A01 | Synthetic output could overwrite a custom reports folder declared in config.yaml | Guards use every path in config.yaml `paths` (plus config.yaml). Missing or unreadable config fails closed. Output roots that overlap or contain a protected path are refused | `test_a01_*`; probe: `paths.reports: demo/custom/reports` refused, sentinel unchanged | `run_member4.py` |
| A02 | Ragged rows and blank or duplicate headers were silently renamed by pandas | CSV is read with the csv module. A blank leading record, blank or duplicate header, or a record whose width differs from the header is refused before any output. Refusal is tested at reader level; a CLI-level run on malformed input is not yet tested | `test_a02_strict_csv_intake`, `test_a02_malformed_input_refused_before_any_output` | `src/cleaning.py` `read_csv_text` |
| A03 | Occurrence identity used the whole raw_ref JSON; copies could disagree silently | Identity is file + locator (`src.raw_ref.occurrence_key`). Identical copies collapse to one; incompatible copies are quarantined as a conflict. raw_ref `source_id` that contradicts the row is rejected. Identical Wikipedia copies collapse; conflicting copies are quarantined. Decisions use the same identity | `test_a03_*` | `src/cleaning.py` |
| A04 | Nested JSON accepted scalars, wrong containers, NaN and duplicate keys; numeric IDs were stringified | Strict JSON loader; per-field container check (lists for authorships, institutions, countries, topics; object for abstract_inverted_index). JSON null is missing; known empties are kept. Non-text source_id or raw_ref is rejected | `test_a04_*` | `src/cleaning.py` |
| A05 | A DOI shared through a different source_id did not link two occurrences of one work | Occurrences are linked transitively by shared source_id or shared non-null DOI (missing DOIs never link). One survivor per group; the DOI is carried to the survivor when the group has exactly one. M2 handoff requires valid JSON arrays for both institutions and authorships on both records; explicit `[]` is valid, missing/invalid values block handoff and are retained as evidence. Incompatible groups are quarantined | `test_a05_*`; order-invariant | `src/cleaning.py` `_link_dedup` |
| A06 | Impossible dates and blank reviewer or reason were accepted in manual decisions | `reviewed_on` must be a real calendar date; reviewer and reason must be non-blank; checks run before any output | `test_a06_*` | `src/cleaning.py` `_load_decisions` |

Verification (this copy): focused tests 61 passed; full suite 551 passed, 1 skipped (Windows drive-letter test); pyflakes clean on changed files. University replay run twice on the real inputs: 60 / 8 / 39 / 4, identical outputs, and identical to the committed official files. Synthetic demo replay: OpenAlex 9 = 4 + 5, Crossref 3 = 2 + 1. The committed demo evidence was regenerated from that replay.

Note on Wikipedia provenance (§12): `data/raw/MANIFEST.csv` currently registers the ROR snapshot only. The Wikipedia snapshot used by the 111 occurrences is not in the manifest; M6 owns the registration and archiving of the legacy evidence.


## 15. Follow-up corrections (A02, A03, A05)

- **A02:** Work CSV intake now requires the exact 14-column header in the specified order. Missing, extra, or reordered columns are rejected at file-read time, and the cleaning function independently checks the DataFrame schema before processing. Generic CSV inputs retain their existing flexible schema behavior.
- **A03:** Repeated Wikipedia rows with the same file+locator identity collapse to one when their content agrees. If copies with the same identity disagree, every copy is quarantined with its original row payload; none is matched. Optional `raw_ref.source_id` metadata does not change occurrence identity.
- **A05:** Duplicate-work linkage remains transitive across shared `source_id` and non-null DOI. A handoff row is emitted only when both duplicate and survivor have valid JSON arrays in `institutions` and `authorships`; `[]` is valid, while missing, JSON null, malformed JSON, or a non-array blocks handoff. Blocked handoffs are recorded in `works_dedup_conflicts.csv`; original rejected-row payloads and change-log values remain the evidence source. The original file+locator coordinates are retained in handoff references.

Verification note: these follow-up corrections were exercised with focused offline tests. A full repository run is not verifiable from the supplied ZIP because it omits `config.yaml`, `src/logging_utils.py`, `src/output_guard.py`, and some real-input files referenced by existing tests. Do not treat a partial test run as a full-suite pass.
