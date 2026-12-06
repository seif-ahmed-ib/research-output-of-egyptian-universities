# Member 2 Handoff — API Collection and DOI/ROR Integration

Branch: `feature/member2-api`

Baseline before R2 corrections: `402be2c`

Owner: Member 2

Status: the R4 leader patch addresses the two remaining A06 cases and passed offline implementation verification. Independent review and Gate B approval remain pending. No real pilot was run.

Correction candidate: same `feature/member2-api` branch; final R3 commit SHA is recorded after commit/push. No live API request was made during R3 correction.

## Scope delivered

- `src/api.py`: side-effect-free HTTP client, bounded retry policy, safe response metadata, OpenAlex and Crossref cursor adapters, ROR lookup, and DOI lookup.
- `src/collect.py`: exact response-byte snapshot adapter using M1 helpers, pilot-manifest support, and deterministic offline extraction to the shared 14-column source schema.
- `src/integration.py`: cleaned-input validation, non-null DOI one-to-one outer merge, deterministic provisional work IDs, field provenance, source mapping, ID-based ROR resolution, unmatched evidence, and generated reports.
- `scripts/member2/pilot.py`: isolated live exploration command with hard caps. It never writes the official manifest or canonical interim outputs.
- `scripts/member2/build_demo.py`: deterministic synthetic bundle builder.
- `demo/member2/`: labeled synthetic inputs and outputs. Nothing in this directory is a research finding.
- Member 2 tests: HTTP/retry/paging, snapshots/extraction, DOI/ROR integration, lineage/reporting, and live-pilot safety gates.

## Current documentation findings

Checked against the official documentation on 5 December 2026:

- OpenAlex supports casual keyless calls, but a free verified API key is required to follow a cursor beyond the first page. Supported `per_page` is 1–100; cursor paging starts with `cursor=*` and follows `meta.next_cursor` until an empty page with a null cursor.
- OpenAlex works can be filtered with `institutions.id`, date filters, and type filters. A ROR lookup is performed through the institutions endpoint; the ROR ID and OpenAlex institution ID are not assumed equal.
- The proposed OpenAlex pilot values `article`, `review`, `conference-paper`, `data-paper`, and `software-paper` are present in the current controlled vocabulary. The latter three are newer categories whose coverage may still be low, so observed counts must be reported rather than assumed.
- Crossref public REST is open; polite access uses `mailto` and an identifying `User-Agent`. The implementation requires `CONTACT_EMAIL` for all Crossref calls.
- Crossref `/v1/works` list calls use `cursor=*`, `rows`, and `message.next-cursor`; the final page is shorter than the requested row count. DOI lookup is kept separate from list queries.

References:

- <https://help.openalex.org/api/authentication/>
- <https://help.openalex.org/api/paging/>
- <https://help.openalex.org/api/filtering/>
- <https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication>
- <https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/>

## Environment

Use Python 3.11 and the pinned dependencies:

```cmd
C:\Users\DELL\AppData\Local\Programs\Python\Python311\python.exe -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
```

Credentials must be supplied locally and never committed:

```cmd
set "OPENALEX_API_KEY=YOUR_VERIFIED_KEY"
set "CONTACT_EMAIL=YOUR_APPROVED_EMAIL"
```

The module reads `os.environ`; it does not auto-load `.env`.

## Commands

### Offline synthetic demo

```cmd
.venv\Scripts\python.exe -m scripts.member2.build_demo
```

Expected teaching fixture cardinality: 3 OpenAlex + 3 Crossref cleaned rows, one shared DOI, five integrated works, and six source mapping rows. Missing DOI rows remain separate.

### Offline extraction from saved pages

```cmd
.venv\Scripts\python.exe -m src.collect --source openalex --input PATH_TO_SAVED_PAGES --output OUTPUT.csv --project-root PILOT_ROOT
.venv\Scripts\python.exe -m src.collect --source crossref --input PATH_TO_SAVED_PAGES --output OUTPUT.csv --project-root PILOT_ROOT
```

Exact pilot replay uses the versioned inventory and manifest instead of a directory glob. Validation of each entry finishes before filtering or publishing, including the requirement that the extract flag be a JSON Boolean:

```cmd
.venv\Scripts\python.exe -m src.collect --source openalex --selection-metadata PILOT_ROOT\data\raw\selection.json --manifest PILOT_ROOT\data\raw\MANIFEST.csv --stream openalex_works --output PILOT_ROOT\data\interim\openalex_works.csv --project-root PILOT_ROOT
.venv\Scripts\python.exe -m src.collect --source crossref --selection-metadata PILOT_ROOT\data\raw\selection.json --manifest PILOT_ROOT\data\raw\MANIFEST.csv --stream crossref_independent --stream crossref_doi_lookup --output PILOT_ROOT\data\interim\crossref_works.csv --project-root PILOT_ROOT
```

### Tiny live exploration (requires M6 approval before execution)

Tiny mode permits 1–2 ROR IDs, exactly one complete year, and 5–10 **selected OpenAlex records across the whole run**. Pulled pages remain complete; `selection.json` controls offline replay. Crossref independent and DOI-lookup limits and the shared HTTP-attempt budget are separate:

```cmd
.venv\Scripts\python.exe -m scripts.member2.pilot ^
  --ror https://ror.org/03q21mh05 ^
  --ror https://ror.org/0176yqn58 ^
  --year 2024 ^
  --limit 6 ^
  --work-type article ^
  --work-type review ^
  --cr-independent-limit 2 ^
  --cr-lookup-limit 3 ^
  --max-pages 6 ^
  --max-http-attempts 24 ^
  --eligible-ror-file data\interim\ror_universities.csv
```

Proposed tiny exploration: Cairo University (`https://ror.org/03q21mh05`) and The American University in Cairo (`https://ror.org/0176yqn58`) for 2024, providing one public and one private example according to the merged Wikipedia handoff. Proposed bounded follow-up after M6 approval: add Alexandria University (`https://ror.org/00mzz1w90`), Egypt-Japan University of Science and Technology (`https://ror.org/02x66tk73`), and Nile University (`https://ror.org/03cg7cp61`), using the complete years 2024–2025. These choices are pilot methodology, not final scope approval.

Each run is isolated under `demo/member2/pilot_runs/<UTC_RUN_ID>/` and contains its own raw pages, six-column manifest, `selection.json`, extracts, ROR→OpenAlex mapping (including unmatched/ambiguous rows), and sanitized JSON evidence report.

Tiny mode deliberately uses OpenAlex pages of two records and Crossref affiliation pages of at most two records. The report separates pulled/selected/nonselected records, streams, pages, lookup hits/misses, retries/attempts and completion status. A cap with continuation or an unknown end of coverage gives partial status and a stream/query reason in the coverage_limits array. A terminal page can complete a bounded sample with nonselected records, and failure retains failed status.

Do not pass `--approved-bounded-pilot` until M6 approves the wider 3–5 university, two-year scope, Crossref request cap, storage, and quota. Even in approved mode the tool caps ROR IDs at five and selected OpenAlex records at 1,000 total.

### Offline integration

```cmd
.venv\Scripts\python.exe -m src.integration ^
  --openalex CLEANED_OPENALEX.csv ^
  --crossref CLEANED_CROSSREF.csv ^
  --universities CLEANED_UNIVERSITIES.csv ^
  --duplicate-lineage ROW_CHANGE_LOG_OR_DUPLICATE_HANDOFF.csv ^
  --duplicate-payloads DUPLICATE_OCCURRENCE_PAYLOADS.csv ^
  --openalex-ror-crosswalk PILOT_ROR_OPENALEX_MAPPING.csv ^
  --output-root demo\member2\review_run ^
  --dataset-mode synthetic ^
  --project-root . ^
  --config config.yaml
```

For a real run, M4 cleaned works and duplicate lineage/payload evidence must be received first. `--dataset-mode real` may write to a disposable, disjoint staging root without weakening the official guards. Any root overlapping configured official paths still requires `--approved-official-write`, must equal the project root, and remains an M6-controlled promotion.

## Callable interfaces

- `request_json(session, url, ..., max_retries=3)` — `max_retries` means retries after the first attempt; returns parsed JSON, exact bytes, and safe metadata.
- `iter_openalex_pages(...)`, `iter_crossref_pages(...)` — yield full validated pages with terminal/truncated context plus `selected_indexes`; terminal state is evaluated before repeated-cursor failure.
- `extract_snapshot_file(..., selected_indexes=None)`, `extract_snapshot_files(..., selections=None)` — strict, network-free re-extraction that preserves original page locators.
- `save_page_snapshot(..., allowed_raw_root=None)` — preflights project containment, run-local raw subtree, manifest compatibility and existing evidence before invoking M1's immutable writer.
- `load_selection_inventory(...)` — validates the versioned pilot inventory against exact manifest rows and raw hashes, then returns only explicitly selected source/stream pages for offline extraction.
- `integrate_works(openalex, crossref, field_priority=None, duplicate_lineage=None, duplicate_payloads=None)` — strict 14-column typed boundary; accepts valid empty sides; resolves physical occurrence edges as a graph independent of row order and excludes true rejects.
- `resolve_institutions(result, cleaned_universities, openalex_institution_to_ror=None)` — ID-only resolution; no fuzzy matching.
- `read_cleaned_csv(...)`, `read_handoff_csv(...)`, `read_openalex_ror_crosswalk(...)` — strict CSV boundaries (duplicate/empty headers and row-width errors fail before output).
- `build_integration_report(...)`, `write_integration_outputs(...)` — reports measured cardinality, uses N/A for zero denominators, preserves empty headers, and preflights all targets/staging paths with the config-aware shared output guard.

## V3 R2/R3 targeted corrections

| Finding | Affected code | Correction and regression evidence | Remaining limitation |
|---|---|---|---|
| A01 | `write_integration_outputs`, `run_pilot`, `_save_page` | Config-aware `SyntheticPaths`/`guarded_output_path` preflight covers output root, every target, staging, manifest and raw pages before mkdir/transport. Protected/nested roots keep sentinel bytes and do not call transport. | Symlink refusal is implemented; four repository symlink probes are skipped on this Windows account because privilege is unavailable. |
| A02 | `save_page_snapshot`, `_preflight_snapshot_paths` | Destination, allowed raw root, manifest schema/rows/hash, cache compatibility, and a manifest path that is a directory are rejected before raw publication. Outside-root and malformed-manifest tests prove no file/byte change. | Raw and manifest publication are sequential, not an invented atomic transaction; a created raw file can require coordinated recovery if later OS publication fails. |
| A03 | `apply_duplicate_lineage` | Graph nodes are physical `(file, locator)` occurrences rather than logical source IDs. Same-ID chains, explicit survivor refs, cycles, dangling/contradictory edges and physical conflicts are validated before logical aggregation. Forward/reversed replay is identical and M3 strict expansion recovers all three physical occurrences. | Cross-source identity is established by the existing DOI merge; lineage edges themselves remain source-local. |
| A04 | `_affiliation_locator`, `_tagged_json_items`, `apply_duplicate_lineage`, `resolve_institutions` | Retained and duplicate evidence share source-native coordinates: OA `/authorships/{a}/institutions/{i}` and Crossref `/author/{a}/affiliation/{i}`. A raw-backed regression opens each `raw_ref`, follows the combined JSON Pointer (including nonzero indexes), and reaches the exact institution. The two affected demo CSVs were regenerated without changing nominal counts. | M4 must supply payload evidence for duplicate occurrences that are absent from its cleaned survivor row; unprovable unresolved coordinates fail rather than being invented. |
| A05 | `validate_cleaned_source`, `_read_csv_records`, `read_cleaned_csv` | Exact ordered schema, logical CSV records, strict JSON shapes, canonical DOI, nonnegative integer citations, source IDs and physical refs are enforced. JSON literal `null` is rejected for required arrays/objects instead of being confused with a missing CSV cell. | DOI syntax validation does not prove DOI registration. |
| A06 | `run_pilot`, `BudgetedSession`, `request_json`, `load_selection_inventory`, collection CLI | Replay validates every entry before filtering using explicit source+stream+extract+envelope combinations, raw envelope shape/count, manifest/hash and indexes. Unknown requested streams and incompatible metadata exit nonzero before publication and preserve existing bytes. Actual CLI five/two replay is byte-identical. Every real HTTP attempt/retry is attributed to a stream with safe outcome/status evidence; stream totals reconcile with the shared budget and selected dispositions. Collection and extraction failures retain raw/manifest/inventory and report failure stage, stream and unprocessed rows. | A real run is intentionally not claimed before M6 approval and credentials; failure before any response has attempt evidence but no invented raw inventory entry. |
| A07 | `request_json` | Safe top-level exceptions use `from None`; raw transport exceptions, URLs, parameters, headers and bodies are never chained/logged. Dummy key/email formatted-traceback regression passes. | Upstream raw response bytes are immutable; any discovered secret-bearing body must be quarantined rather than rewritten/published. |
| A08 | `_read_json_bytes`, `extract_snapshot_file` | Strict decoder rejects duplicate keys/nonfinite constants. Crossref `items` presence selects list semantics; null/scalar/object `items` fail, empty list is valid, and singleton lookup uses `/message`. | Envelope type comes from the saved response shape; callers should retain stream provenance in the pilot report. |
| A09 | `resolve_institutions`, `read_openalex_ror_crosswalk`, CLI | Crosswalk IDs are validated as OpenAlex institution IDs and the mapping is applied only to OpenAlex evidence. The same literal ID in Crossref remains unresolved; direct-vs-mapped ROR contradiction becomes `conflicting_ror_evidence`. | No fuzzy/name/parent promotion is performed; non-eligible IDs remain unresolved. |
| Staging | `write_integration_outputs`, integration CLI | Real data may be written atomically to a disposable disjoint staging root. Configured official paths and their parents/children remain protected, sentinels remain unchanged on refusal, and official promotion still requires explicit M6 approval. | Staging output is not an official publication or approval to start full collection. |

## Offline acceptance evidence

- R4 targeted regression: `12 passed`, including actual CLI replay sentinel and mock pilot coverage cases.
- R4 focused Member 2 suite: `134 passed`.
- R4 full repository suite: `621 passed, 4 skipped`; all skips are Windows symlink privilege limitations.
- R4 disposable demo replay: all 10 artifacts match the committed copies after line-ending normalization.
- Synthetic cardinality remains 3 OA + 3 CR → 5 works, 6 logical mapping keys, 1 unmatched affiliation.
- `python -m pip check` and `git diff --check` are required again immediately before commit.

## Handoff to Member 4 (Rawda)

As soon as a live pilot succeeds, send these files from the run directory:

1. `data/interim/openalex_works.csv`
2. `data/interim/crossref_works.csv`
3. `data/interim/ror_openalex_mapping.csv`
4. `data/raw/MANIFEST.csv` and the referenced raw pages
5. `reports/pilot_report.json`
6. `data/raw/selection.json` and offline replay command/notes

Message: these are pre-cleaning pilot occurrences. DOI values are raw, repeated occurrences are intentional, missing source fields remain missing, and `raw_ref` points to the supplied immutable page. They must not be presented as final coverage or copied into final datasets.

## Policy and review notes

- `work_id` currently uses documented `wk_` + first 16 SHA-256 hexadecimal characters. This is provisional and parameter-independent; a policy change is an explicit team decision.
- Null DOI values never join each other. Duplicate non-null DOI or duplicate source identity in cleaned handoff stops the run rather than silently dropping rows.
- Unified citation count is OpenAlex only. Crossref citation evidence stays in its source extract.
- OpenAlex and Crossref authorship/institution evidence is retained with source identity. Foreign affiliations are retained and counted separately; missing/unknown Egyptian identities are reported, never guessed by name.
- Crossref `query.affiliation` produces candidates only. Record-level affiliation evidence must be checked before treating any result as university-scoped.
- The actual M1 helper `src.files.canonical_raw_ref` only accepts ROR ZIP and Wikipedia locators. API occurrences therefore use the already merged general `src.raw_ref` validator plus M1's canonical project-path helper. This compatibility fact should be reviewed before freezing the shared contract.
- Saved response bodies are the bytes exposed by `requests` after HTTP content decoding; SHA-256 is computed over exactly those persisted bytes before offline extraction.
- No code modifies `src/pipeline.py`, `config.yaml`, `requirements.txt`, `data/final`, or the official manifest.

## Remaining gates

- Gate A R3 code corrections are ready for M6 review; final commit SHA is recorded after commit/push.
- Proposed tiny approval request: Cairo University (`03q21mh05`) + AUC (`0176yqn58`), year 2024, OA selected total 6, CR independent 2, DOI lookups 3, max pages/query 6, shared HTTP attempts 24. This is not executed until M6 explicitly approves.
- Local `OPENALEX_API_KEY` and `CONTACT_EMAIL` are required after approval; values must never be copied into Git, screenshots or reports.
- M6 approval is required before wider pilot/full acquisition, official manifest registration, large storage, source priority, or final ID policy.
- Real integration waits for M4's cleaned source files and duplicate-survivor lineage. The engine and synthetic acceptance evidence do not wait for that handoff.
