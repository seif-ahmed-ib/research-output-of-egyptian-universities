# Member 2 Handoff — API Collection and DOI/ROR Integration

Branch: `feature/member2-api`

Baseline: `2c60c10`

Owner: Member 2

Status: A01–A09 code corrections implemented and verified offline; Gate B remains open until M6 approves the tiny live scope and local credentials are available.

Correction candidate: based on `b36373b`; do not merge until Gate A review and Gate B decision.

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
  --max-http-attempts 24
```

Proposed tiny exploration: Cairo University (`https://ror.org/03q21mh05`) and The American University in Cairo (`https://ror.org/0176yqn58`) for 2024, providing one public and one private example according to the merged Wikipedia handoff. Proposed bounded follow-up after M6 approval: add Alexandria University (`https://ror.org/00mzz1w90`), Egypt-Japan University of Science and Technology (`https://ror.org/02x66tk73`), and Nile University (`https://ror.org/03cg7cp61`), using the complete years 2024–2025. These choices are pilot methodology, not final scope approval.

Each run is isolated under `demo/member2/pilot_runs/<UTC_RUN_ID>/` and contains its own raw pages, six-column manifest, `selection.json`, extracts, ROR→OpenAlex mapping (including unmatched/ambiguous rows), and sanitized JSON evidence report.

Tiny mode deliberately uses OpenAlex pages of two records and Crossref affiliation pages of at most two records. The report separates pulled/selected/nonselected records, streams, pages, lookup hits/misses, retries/attempts and completion status.

Do not pass `--approved-bounded-pilot` until M6 approves the wider 3–5 university, two-year scope, Crossref request cap, storage, and quota. Even in approved mode the tool caps ROR IDs at five and selected OpenAlex records at 1,000 total.

### Offline integration

```cmd
.venv\Scripts\python.exe -m src.integration ^
  --openalex CLEANED_OPENALEX.csv ^
  --crossref CLEANED_CROSSREF.csv ^
  --universities CLEANED_UNIVERSITIES.csv ^
  --duplicate-lineage ROW_CHANGE_LOG_OR_DUPLICATE_HANDOFF.csv ^
  --openalex-ror-crosswalk PILOT_ROR_OPENALEX_MAPPING.csv ^
  --output-root demo\member2\review_run ^
  --dataset-mode synthetic ^
  --project-root . ^
  --config config.yaml
```

For a real run, M4 cleaned works and duplicate lineage must be received first. M6 coordinates promotion to canonical `data/interim` and `reports` paths.

## Callable interfaces

- `request_json(session, url, ..., max_retries=3)` — `max_retries` means retries after the first attempt; returns parsed JSON, exact bytes, and safe metadata.
- `iter_openalex_pages(...)`, `iter_crossref_pages(...)` — yield full validated pages with terminal/truncated context plus `selected_indexes`; terminal state is evaluated before repeated-cursor failure.
- `extract_snapshot_file(..., selected_indexes=None)`, `extract_snapshot_files(..., selections=None)` — strict, network-free re-extraction that preserves original page locators.
- `save_page_snapshot(..., allowed_raw_root=None)` — preflights project containment, run-local raw subtree, manifest compatibility and existing evidence before invoking M1's immutable writer.
- `integrate_works(openalex, crossref, field_priority=None, duplicate_lineage=None)` — strict 14-column typed boundary; accepts valid empty sides; resolves duplicate edges as a graph independent of row order and excludes true rejects.
- `resolve_institutions(result, cleaned_universities, openalex_institution_to_ror=None)` — ID-only resolution; no fuzzy matching.
- `read_cleaned_csv(...)`, `read_handoff_csv(...)`, `read_openalex_ror_crosswalk(...)` — strict CSV boundaries (duplicate/empty headers and row-width errors fail before output).
- `build_integration_report(...)`, `write_integration_outputs(...)` — reports measured cardinality, uses N/A for zero denominators, preserves empty headers, and preflights all targets/staging paths with the config-aware shared output guard.

## V3 targeted corrections (A01–A09)

| Finding | Affected code | Correction and regression evidence | Remaining limitation |
|---|---|---|---|
| A01 | `write_integration_outputs`, `run_pilot`, `_save_page` | Config-aware `SyntheticPaths`/`guarded_output_path` preflight covers output root, every target, staging, manifest and raw pages before mkdir/transport. Protected/nested roots keep sentinel bytes and do not call transport. | Symlink refusal is implemented; four repository symlink probes are skipped on this Windows account because privilege is unavailable. |
| A02 | `save_page_snapshot`, `_preflight_snapshot_paths` | Destination, allowed raw root, manifest schema/rows/hash and cache compatibility are validated before immutable publication. Outside-root and malformed-manifest tests prove no file/byte change. | Raw and manifest publication are sequential, not an invented atomic transaction; a created raw file can require coordinated recovery if later OS publication fails. |
| A03 | `apply_duplicate_lineage` | Builds and validates all occurrence edges first; detects cycles, dangling/contradictory edges, fake survivor locators and physical conflicts; resolves chains independently of row order. M3 `expand_mapping(..., allow_missing_occurrences=False)` replay passes. | Cross-source identity is established by the existing DOI merge; lineage edges themselves remain source-local. |
| A04 | `_tagged_json_items`, `apply_duplicate_lineage`, `resolve_institutions` | Institution/authorship payload carries contributor `raw_ref` and original affiliation coordinate; repeated identical evidence is deduplicated only by occurrence+coordinate+payload; conflicting evidence fails. True rejects are not mapped. | M4 must still supply duplicate payload or a documented recoverable rejected payload for evidence not present in its row-change log. |
| A05 | `validate_cleaned_source`, `_read_csv_records`, `read_cleaned_csv` | Exact ordered schema, logical CSV records, strict JSON shapes, canonical DOI, nonnegative integer citations, source IDs and physical refs are enforced. Header-only OA/CR/both inputs produce header-only outputs and N/A rates. | DOI syntax validation does not prove DOI registration. |
| A06 | API iterators and `run_pilot` | Terminal Crossref pages end before repeat checks; full repeated cursors fail. Full pulled pages and manifest counts are retained while selection masks bound extraction. Tiny scope, per-stream caps, page cap and one shared attempt budget are validated before I/O. ROR miss is persisted unmatched. | A real run is intentionally not claimed before M6 approval and credentials. |
| A07 | `request_json` | Safe top-level exceptions use `from None`; raw transport exceptions, URLs, parameters, headers and bodies are never chained/logged. Dummy key/email formatted-traceback regression passes. | Upstream raw response bytes are immutable; any discovered secret-bearing body must be quarantined rather than rewritten/published. |
| A08 | `_read_json_bytes`, `extract_snapshot_file` | Strict decoder rejects duplicate keys/nonfinite constants. Crossref `items` presence selects list semantics; null/scalar/object `items` fail, empty list is valid, and singleton lookup uses `/message`. | Envelope type comes from the saved response shape; callers should retain stream provenance in the pilot report. |
| A09 | `resolve_institutions`, `read_openalex_ror_crosswalk`, CLI | Crosswalk IDs are validated and wired through `--openalex-ror-crosswalk`; direct-vs-mapped ROR contradiction becomes `conflicting_ror_evidence`, never a silent resolution. | No fuzzy/name/parent promotion is performed; non-eligible IDs remain unresolved. |

## Offline acceptance evidence

- Focused Member 2 suite: `98 passed`.
- Full repository suite: `585 passed, 4 skipped`; all skips are Windows symlink privilege limitations, not claimed passes.
- Demo replay: two disposable roots, 10 files each, identical relative paths and SHA256 (`DIFF=0`).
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

- Gate A code corrections are ready for M6 review; final commit SHA is recorded after commit/push.
- Proposed tiny approval request: Cairo University (`03q21mh05`) + AUC (`0176yqn58`), year 2024, OA selected total 6, CR independent 2, DOI lookups 3, max pages/query 6, shared HTTP attempts 24. This is not executed until M6 explicitly approves.
- Local `OPENALEX_API_KEY` and `CONTACT_EMAIL` are required after approval; values must never be copied into Git, screenshots or reports.
- M6 approval is required before wider pilot/full acquisition, official manifest registration, large storage, source priority, or final ID policy.
- Real integration waits for M4's cleaned source files and duplicate-survivor lineage. The engine and synthetic acceptance evidence do not wait for that handoff.
