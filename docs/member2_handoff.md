# Member 2 Handoff — API Collection and DOI/ROR Integration

Branch: `feature/member2-api`

Baseline: `2c60c10`

Owner: Member 2

Status: offline implementation and synthetic demonstration complete; live pilot is blocked only by local credentials.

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

### Tiny live exploration

The default command permits at most two ROR IDs and ten pulled records per query:

```cmd
.venv\Scripts\python.exe -m scripts.member2.pilot --ror https://ror.org/EXAMPLE --year 2024 --limit 10 --work-type article --work-type review
```

Proposed tiny exploration: Cairo University (`https://ror.org/03q21mh05`) and The American University in Cairo (`https://ror.org/0176yqn58`) for 2024, providing one public and one private example according to the merged Wikipedia handoff. Proposed bounded follow-up after M6 approval: add Alexandria University (`https://ror.org/00mzz1w90`), Egypt-Japan University of Science and Technology (`https://ror.org/02x66tk73`), and Nile University (`https://ror.org/03cg7cp61`), using the complete years 2024–2025. These choices are pilot methodology, not final scope approval.

Each run is isolated under `demo/member2/pilot_runs/<UTC_RUN_ID>/` and contains its own raw pages, manifest, extracts, ROR→OpenAlex mapping, and sanitized JSON evidence report.

Tiny mode deliberately uses OpenAlex pages of at most five records and Crossref affiliation pages of at most two records so a ten-record exploration exercises cursor continuation instead of proving only a single request.

Do not pass `--approved-bounded-pilot` until M6 approves the wider 3–5 university, two-year scope, Crossref request cap, storage, and quota. Even in approved mode the tool caps ROR IDs at five and selected records at 1,000 per query.

### Offline integration

```cmd
.venv\Scripts\python.exe -m src.integration ^
  --openalex CLEANED_OPENALEX.csv ^
  --crossref CLEANED_CROSSREF.csv ^
  --universities CLEANED_UNIVERSITIES.csv ^
  --duplicate-lineage ROW_CHANGE_LOG_OR_DUPLICATE_HANDOFF.csv ^
  --output-root demo\member2\review_run ^
  --dataset-mode synthetic
```

For a real run, M4 cleaned works and duplicate lineage must be received first. M6 coordinates promotion to canonical `data/interim` and `reports` paths.

## Callable interfaces

- `request_json(session, url, ..., max_retries=3)` — `max_retries` means retries after the first attempt; returns parsed JSON, exact bytes, and safe metadata.
- `iter_openalex_pages(...)`, `iter_crossref_pages(...)` — yield full validated pages with terminal/truncated context.
- `extract_snapshot_file(...)`, `extract_snapshot_files(...)` — network-free re-extraction.
- `save_page_snapshot(...)` — consumes M1's immutable writer and sequential manifest registrar.
- `integrate_works(openalex, crossref, field_priority=None, duplicate_lineage=None)` — returns works, source mapping, empty unmatched table, and measured stats; contributing duplicate source IDs/occurrences are attached to their accepted survivor.
- `resolve_institutions(result, cleaned_universities, openalex_institution_to_ror=None)` — ID-only resolution; no fuzzy matching.
- `build_integration_report(...)`, `write_integration_outputs(...)` — reports measured cardinality and preserves empty headers.

## Handoff to Member 4 (Rawda)

As soon as a live pilot succeeds, send these files from the run directory:

1. `data/interim/openalex_works.csv`
2. `data/interim/crossref_works.csv`
3. `data/interim/ror_openalex_mapping.csv`
4. `data/raw/MANIFEST.csv` and the referenced raw pages
5. `reports/pilot_report.json`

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

- Local `OPENALEX_API_KEY` and `CONTACT_EMAIL` are required before collecting live evidence.
- M6 approval is required before wider pilot/full acquisition, official manifest registration, large storage, source priority, or final ID policy.
- Real integration waits for M4's cleaned source files and duplicate-survivor lineage. The engine and synthetic acceptance evidence do not wait for that handoff.
