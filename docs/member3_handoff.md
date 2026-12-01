# Member 3 Handoff — Phase 3 (Scraping, Abstracts, Text)

**Owner:** Samira (M3)  
**Based on:** `Project23_Phase3_Final_Handoff_V3`  
**Workspace:** Team repository clone, branch `feature/member3-text`

## Status summary

M3 code, tests, documentation, Wikipedia snapshot, and workflow files have been copied into the local team repository clone on branch `feature/member3-text`.

A Wikipedia fetch was successfully run, producing a dated HTML snapshot and a parsed university CSV. The mixed workflow subsequently read the real Wikipedia CSV and used explicitly identified synthetic M2/M5 inputs for downstream demonstrations.

**Important:** The dated Wikipedia snapshot and proposed manifest entry are present in the team repository working tree. Registration in the official shared `data/raw/MANIFEST.csv` through M1's approved helper is still pending. M2/M5 downstream data remains synthetic. The M3 files have been copied to `feature/member3-text`; final review, commit, push, and PR creation are still pending.

---

## 1. Status of M3-001 … M3-008 and section 5/13A items

| Item | Status | Evidence |
|---|---|---|
| M3-001 canonical raw_ref | Done (draft contract) | `src/raw_ref.py`; tests `test_canonical_raw_ref_resolves_to_file_and_locator` |
| M3-002 shared manifest | Partly complete | Proposed entry generated; M1 helper is not available, so official shared manifest registration remains pending |
| M3-003 exact-byte hashing | Done | `download_snapshot` saves `response.content` unchanged; `test_exact_bytes_including_crlf_are_saved_and_hashed` |
| M3-004 immutable snapshots, fail-closed cache | Done | Exclusive create (`"xb"`); `load_verified_snapshot` checks hash and registration; tests cover immutable snapshots, tampering, and unregistered files |
| M3-005 keep occurrences | Done | No duplicate filtering; duplicate names are reported as observations; ambiguous years are logged and left null |
| M3-006 config, logging, contact gate | Done locally; shared integration pending | `src/scraper_config.py`; UTC CLI logging; contact read from `WIKIPEDIA_CONTACT_EMAIL`; no `input()` |
| M3-007 retrieval timestamp | Done | New download uses real UTC time; cache uses registered timestamp only; invalid registered timestamp becomes `timestamp_unresolved` |
| M3-008 tests | Done | Scraping tests and supporting test modules |
| Sec. 5: offline parse, no HTTP | Done | `parse_snapshot(bytes, …)`; `test_offline_parse_makes_no_http_request` |
| Sec. 5: rowspan/colspan/nested tables | Done | `build_grid`; corresponding tests |
| Sec. 5: stable locators | Done | `tableN/rowM` and `listN/itemM`; numbering counts all top-level elements before filtering |
| Sec. 6: reconstruction | Done | `src/abstract_rebuilder.py`; specification table cases pass |
| Sec. 6: strict JSON duplicate keys | Done at decode boundary | `strict_json_loads`; typed mappings built elsewhere cannot be re-checked |
| Sec. 7: normalization, stopwords | Done | `src/text_processing.py`; `normalize_name_for_matching` keeps original names untouched |
| Sec. 8: topics | Done (proposed rules) | Per-field matching; coverage is reported separately from no-match |
| Sec. 9: selection, mapping, top terms | Done | `expand_mapping`, `build_work_abstracts`, `validate_work_university`, `count_top_terms` |
| Sec. 10: synthetic output guard | Done | `src/output_guard.py`; CLI refusals verified |
| Sec. 12/13A: Wikipedia fetch and parsed output | Successfully run locally | Dated HTML snapshot, parsed CSV, 111 rows, and mixed workflow output |
| Sec. 12: official manifest registration | Pending M1 | Proposed manifest entry exists; official shared manifest has not been updated |
| Sec. 12: PR | Not done | M3 files copied to the local feature branch; final review, commit, push, and PR creation remain pending |

## 2. Wikipedia snapshot and remaining blockers

### 2.1 Local Wikipedia fetch evidence

The following command was run successfully in the local Windows workspace after setting `WIKIPEDIA_CONTACT_EMAIL`:

```powershell
python -m src.scraping fetch
```

The CLI reported:

```text
rows=111 group_counts={'National': 33, 'Private': 50, 'Public': 28}
missing_years=2
duplicate_name_observations=0
ambiguous_years=1
skipped=2
```

The generated local snapshot was:

```text
data/raw/wikipedia/list_of_universities_in_egypt__20261201T183447Z.html
```

Recorded snapshot metadata:

| Field | Value |
|---|---|
| File size | 361,066 bytes |
| Retrieval timestamp (UTC) | 2026-12-01T18:34:47Z |
| SHA-256 | `e26dfae4b41af27d3d99aacfde60282a82da0c27dc4ba41dd247fe35bc46cd70` |
| Parsed rows | 111 |
| National | 33 |
| Private | 50 |
| Public | 28 |

The generated proposed manifest entry records the same snapshot path, source URL, timestamp, hash, and row count.

**Manifest limitation:** `docs/m3_handoff/proposed_manifest_entry_wikipedia.csv` is a proposed row only. It is NOT the official shared `data/raw/MANIFEST.csv`. M1's approved helper must register the snapshot during team integration.

The local run output and generated metadata are evidence of the successful run in this workspace. The team must still complete official manifest registration and verify the shared repository copy during integration.

### 2.2 Offline parse

The scraper supports parsing a registered snapshot without making an HTTP request:

```cmd
python -m src.scraping parse --snapshot data\raw\wikipedia\<snapshot>.html --sha256 <hash> --out data\interim\wikipedia_universities.csv
```

The snapshot must be registered in the shared manifest before using the verified offline-parse path.

### 2.3 Remaining blockers (not local test failures)

1. **Repository sync / PR.** M3 files have been copied into the local team repository clone on `feature/member3-text`. The changes have not yet been committed, pushed, or submitted as a PR. Do not overwrite M1/M2/M4/M5/M6-owned files.

2. **M1 helper and shared utilities.** `raw_ref.canonical_raw_ref` is a local draft serializer. Manifest registration, `logging_utils.py`, and the real `config.yaml` keys are pending M1/M6 wiring.

3. **Legacy snapshot mismatch.** An earlier handoff reported a mismatch between a legacy HTML file and its manifest hash. That legacy file is not the current dated snapshot documented above. The team repository owner should investigate and archive the legacy evidence without deleting it.

4. **Text-stage real runs.** M2 extracts, mapping, parent tables, and M5 links are not available in this M3 workspace. The mixed workflow uses synthetic placeholders for these inputs. M6 must run the same functions on the real team inputs.

5. **Python version.** The current local Windows environment passed the commands listed in section 3. Record the exact interpreter version using `python --version` when preparing the final team PR. The earlier sandbox/build environment version statements should not be treated as proof of the local Windows interpreter version.

## 2.4 Mixed workflow: real Wikipedia, synthetic M2/M5

The command below completed successfully:

```cmd
python -m src.mixed_workflow
```

Its output reported:

```json
{
  "wikipedia_source": "REAL_LIVE_WIKIPEDIA_FETCH",
  "wikipedia_rows": 111,
  "wikipedia_groups": {
    "Private": 50,
    "National": 33,
    "Public": 28
  },
  "m2_extracts_source": "SYNTHETIC_PLACEHOLDER",
  "m5_work_university_source": "SYNTHETIC_PLACEHOLDER",
  "downstream_outputs_are_synthetic": true
}
```

The workflow reads the real Wikipedia university CSV for the university-list input. It then uses clearly named synthetic M2-style extracts/work mapping and M5-style `work_university` links.

The downstream abstract reconstruction, topic classification, and top-terms outputs are therefore demonstrations using synthetic inputs. They must not be reported as real research-output results.

The workflow does not fall back to `wikipedia_synthetic.html` for its university-list input.

Synthetic downstream files are confined to `demo/member3/`. Some filenames include `_synthetic`; other filenames such as `reconstructed_abstracts.csv`, `research_topics.csv`, and `university_top_terms.csv` are also synthetic demo outputs and must not be treated as real research results. The original `python -m src.synthetic_demo` remains an offline fixture/test workflow and is not live-source evidence.

---

## 3. Commands and actual local results

Set the contact email in the local environment before fetching:

```powershell
$env:WIKIPEDIA_CONTACT_EMAIL = "your-contact-email"
```

Commands run:

```powershell
python -m pip check
python -B -m pytest -q -p no:cacheprovider
python -m src.scraping fetch
python -m src.mixed_workflow
```

### Actual results

**Dependency check:**

```text
No broken requirements found.
```

**Automated tests:**

```text
125 passed, 1 skipped
```

**Wikipedia fetch:**

```text
rows=111
group_counts={'National': 33, 'Private': 50, 'Public': 28}
missing_years=2
duplicate_name_observations=0
ambiguous_years=1
skipped=2
```

**Mixed workflow:**

Completed successfully. It reported 111 Wikipedia rows and explicitly identified M2/M5 inputs and downstream outputs as synthetic.

The 125-test result was rerun in the team repository clone. The Wikipedia fetch evidence was recorded in the local M3 workspace, and the mixed workflow was also rerun successfully in the team repository clone. These results do not establish that M1's official shared manifest registration is complete.

### CLI behaviour checked

- `parse` on an unregistered file: refused, exit 2.
- `parse --synthetic --out data\interim\…`: refused because it escapes the demo root, exit 2.
- `parse --synthetic --out demo\member3\output\…`: written.
- `fetch` without a contact email: refused before any HTTP request, exit 2.

---

## 4. Synthetic workflow evidence (`demo/member3/`)

These are synthetic inputs only. The source URL in demo outputs is a label and is not evidence that the demo data came from Wikipedia.

- Wikipedia fixture: 3 rows (Public 2, Private 1); one blank year and one ambiguous year (left null and logged).
- Reconstruction: complete 2, partial 1, missing 2, invalid 1 (duplicate JSON key).
- Topics: `clinical trial using machine learning` gives Computer + Medicine; the title-to-abstract boundary does not join phrases.
- Selection: WRK1 has two complete texts, so `conflict=true` and `fallback_used=true` (no source priority configured).
- Top terms (`top_n = 5`, default stopwords): UNI_A research 2, data 2, science 1; UNI_B research 2, data 1. Each work counts once per linked university.
- Re-running gives byte-identical outputs.

Run:

```cmd
python -m src.synthetic_demo
```

This writes only to `demo/member3/`.

---

## 5. Decisions made without guidance (defaults, changeable)

| Decision | Default | Why / where to change |
|---|---|---|
| Ambiguous founding year (two distinct years) | null, logged | Do not invent a year; policy to be confirmed with M4/M5 |
| Digit-only tokens | Dropped from frequency | Years would dominate top terms; `tokenize` |
| Stopwords | EN + AR local list, version `2026.1-local` | Pass `stopwords=` to change; no runtime download |
| Top-N | 20 in API, 5 in synthetic demo | Proposed, not team value |
| Source priority | None; deterministic fallback by raw_ref | Fixture use only; team must approve |
| Keyword rules | Proposed rules in spec | Not an approved taxonomy |
| Retry policy | 3 attempts for 429/5xx and connection errors; 403 never retried | `MAX_ATTEMPTS`, `RETRY_BACKOFF_SECONDS` |
| Request spacing | At least 1 second between requests, including robots, retries, and page | `RequestPacer` |
| Locator numbering | Count all top-level tables and lists before filtering | Stable raw locators |
| Name cell with nested table | Nested table text removed from the name | Prevents inner rows leaking into outer name |
| Duplicate contributor / duplicate logical key | Rejected, not silently deduplicated | M2 mapping contract |

---

## 6. Interfaces (for M5/M6)

- `raw_ref.canonical_raw_ref(file, locator) -> str`
- `raw_ref.parse_raw_ref(value) -> (file, locator)`
- `strict_json_loads(text)`
- `scraping.download_snapshot(*, project_root, raw_dir, session, pacer, now) -> Snapshot`
- `scraping.load_verified_snapshot(path, *, expected_sha256, project_root, manifest_path) -> Snapshot`
- `scraping.parse_snapshot(body: bytes, *, rel_path, source_url) -> (DataFrame, ParseReport)`
- `abstract_rebuilder.rebuild_abstract(index) -> (text|None, status, reason)`
- `abstract_rebuilder.reconstruct_abstracts(extracts: DataFrame) -> DataFrame[source, source_id, abstract, status, raw_ref]`
- `abstract_rebuilder.expand_mapping(mapping, extracts, *, allow_missing_occurrences=False) -> DataFrame[raw_ref, source, source_id, work_id]`
- `abstract_rebuilder.build_work_abstracts(expanded, reconstructed, source_priority=None) -> DataFrame`
- `abstract_rebuilder.select_abstract(candidates, source_priority=None) -> dict`
- `abstract_rebuilder.validate_work_university(links, eligible_works=None, cleaned_universities=None)`
- `text_processing.normalize_name_for_matching(value) -> str|None` (for M4 matching only)
- `text_processing.tokenize(value, stopwords=None) -> list[str]`
- `text_processing.classify_occurrences(occurrences, compiled=None) -> (DataFrame[source, source_id, topic, raw_ref], summary)`
- `text_processing.count_top_terms(links, work_abstracts, *, top_n=20, stopwords=DEFAULT_STOPWORDS) -> (DataFrame[university_id, term, frequency], coverage)`
- `output_guard.write_synthetic_csv(df, target, *, synthetic=True, project_root, demo_root, protected_extra)`

---

## 7. Open items for M1 / M4 / M5 / M6

- **M1:** Replace `raw_ref.canonical_raw_ref` with M1's serializer; register the dated Wikipedia snapshot through M1's manifest writer; confirm the `rows` counting convention (currently raw extracted occurrences).
- **M4:** Review ambiguous cases from the handoff (do not fix them manually in M3):
  - `The Egyptian E-learning University` (National) vs `Egyptian e-Learning University` (Private).
  - `Zewail City …` parent mapping.
  - `Arab Academy …` and `Canadian International College` eligibility.
  - `European Universities in Egypt (…)` composite row.
  - `Al-Azhar University` missing year.
- **M4:** Matching key is available as `normalize_name_for_matching`; fuzzy matching and thresholds belong to M4.
- **M5 / M6:** Supply verified `work_university` and parent tables before any real top-terms run; validate source/ID agreement with real extracts.
- **M6:** Shared `logging_utils.py` and the real `config.yaml` were not available. The scraper reads a `wikipedia` section through `src/scraper_config.py` and uses standard-library logging with UTC timestamps. Align key names and switch to the shared logger when merged.
- **M6:** Review/archive the legacy raw file and its manifest row. The current local dated snapshot is separate from that legacy file.
- **M6:** Repeat the real-output run after the official manifest and real M2/M5 inputs are available.
- **Team repository:** M3 files are copied into the local feature branch. Complete the final review, then create one consolidated PR without overwriting other members' files.

---

## 8. Not verified / limitations

- A local Wikipedia fetch and mixed workflow were successfully run, and the local run reported 111 rows (National 33, Private 50, Public 28). The dated HTML snapshot and proposed manifest entry were generated in the local workspace.
- The proposed manifest row is not registered in the official shared `data/raw/MANIFEST.csv`. M1 registration and team-repository verification remain pending.
- The M2 extracts, mapping, parent tables, and M5 `work_university` links are synthetic placeholders in the current mixed workflow. Abstract reconstruction, topic, and top-term outputs from that workflow are demonstrations, not real downstream research results.
- Parser unit tests use synthetic HTML that mimics Wikipedia structure (`mw-parser-output`, `mw-heading`, and `wikitable`). The live fetch command produced a parsed CSV, but a separate team review of the live page's structure and ambiguous rows is still appropriate.
- The reconstruction keeps duplicate-key rejection at the JSON decode boundary only. Typed mappings built elsewhere cannot be re-checked.
- Final commit, push, and PR creation are still pending. M1 manifest registration, M4 review, and M5/M6 real-data integration are also pending.

