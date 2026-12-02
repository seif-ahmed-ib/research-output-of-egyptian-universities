# Member 3 handoff — Phase 3 V3 targeted corrections

| Item | Value |
|---|---|
| Owner and target | Samira (M3), `feature/member3-text`, [PR #8](https://github.com/seif-ahmed-ib/research-output-of-egyptian-universities/pull/8) |
| Independent review baseline | `1e29982303cbc34599747b61beeea5d6fbe0f9a1` |
| Synchronized main baseline | `a1f9d4ebf78004ac5de839f2322278e32623fd45` |
| Tested source and test commit | `5ea3e80faa6249ac7429b48431e8f1aeda2bf90a` |
| Test environment | Linux, Python 3.11.18, dependencies from the repository's pinned `requirements.txt` |

## A01–A07 evidence matrix

| ID | Command or acceptance test | Expected | Observed |
|---|---|---|---|
| A01 | Fresh local clone with `core.autocrlf=true`, `git ls-files --eol`, `wc -c`, `sha256sum`; verified offline replay twice | Git preserves exact bytes and the replay matches all 111 rows and six columns | Git reported `attr/-text` and `i/lf w/lf`. Size and SHA-256 matched. Both replays were byte-identical with zero cell differences from the pinned CSV. Native Windows acceptance remains pending. |
| A02 | `tests/test_scraping.py`, verified cache and CLI-refusal cases | One canonical manifest row with valid UTC acquisition metadata; failures precede publication | Valid registration replayed. Identical and conflicting duplicates, missing row or required field, unresolved or non-UTC time, hash mismatch, and the legacy manifest were refused. Existing CSV and raw bytes were preserved on refusal. |
| A03 | `tests/test_abstract_rebuilder.py`, path and occurrence metadata cases | Canonical relative POSIX paths; identity by file and locator | POSIX/Windows absolute paths, drive-relative paths, UNC and traversal were rejected. References with and without matching metadata joined; duplicate identities and contradictory metadata were rejected. Shared serializer review remains with M1/M6. |
| A04 | `tests/test_scraping.py`, sibling, nested, and pinned replay cases | Siblings discard stale classification and children can inherit an active parent | Public, nested Public, Miscellaneous Unknown, and next top-level Unknown matched expectations. Pinned counts stayed Public 28, Private 50, National 33. Existing table, rowspan, colspan, and ambiguity cases passed. |
| A05 | `tests/test_synthetic_demo.py`, `tests/test_mixed_workflow.py`, and both CLI demos twice in disposable roots | Preflight every destination before writes; preserve sentinels and tracked artifacts | Both entry points refused protected/custom destinations, missing context and staging symlink escapes. Symlink cases ran on Linux. Input and output sentinels survived. Before/after porcelain and all 21 tracked raw/demo SHA-256 values matched. |
| A06 | `tests/test_mixed_workflow.py` and two mixed CLI runs with the dated snapshot | Caller-supplied or contradictory input stays unverified; matching replay is verified offline; downstream output stays synthetic | Missing evidence, wrong hash, wrong source URL and unrelated CSV were unverified. The real pinned CSV earned `VERIFIED_OFFLINE_WIKIPEDIA_SNAPSHOT` on replay. Both runs produced identical files and summaries. |
| A07 | `tests/test_scraping.py` mocked HTTP and `tests/test_scraper_config.py` | Close owned sessions on success and failure, preserve injected sessions, respect retry delays and pacing | Session ownership passed for success, HTTP/robots failures and write failure. Longer delta-seconds and HTTP-date headers were honored, invalid headers fell back to backoff, and a delay over the configured limit stopped the retry. Contact, robots and pacing tests passed. |

## Reproduction and acceptance

The dated snapshot is `data/raw/wikipedia/list_of_universities_in_egypt__20261201T183447Z.html`. Its recorded acquisition time is `2026-12-01T18:34:47Z`. The expected size is **361,066 bytes** and SHA-256 is `e26dfae4b41af27d3d99aacfde60282a82da0c27dc4ba41dd247fe35bc46cd70`. Offline reproduction matched the committed CSV, including two missing years, one ambiguous year and two skipped structures. The M3 proposed manifest row was copied to a temporary file for the acceptance run. M6 owns official registration through M1's accepted writer.

Set `core.autocrlf=true` locally before checkout in a disposable clone to reproduce the line-ending condition. Leave repository attributes and raw bytes intact.

```sh
git clone --no-checkout --branch feature/member3-text <repository-or-local-clone> <disposable-checkout>
cd <disposable-checkout>
git config --local core.autocrlf true
git checkout
scratch=$(mktemp -d)
snapshot=data/raw/wikipedia/list_of_universities_in_egypt__20261201T183447Z.html
digest=e26dfae4b41af27d3d99aacfde60282a82da0c27dc4ba41dd247fe35bc46cd70

git status --porcelain=v1 --untracked-files=all > "$scratch/status.before"
git ls-files -z -- data/raw demo/member3 | xargs -0 sha256sum > "$scratch/hashes.before"
git ls-files --eol -- "$snapshot"
wc -c "$snapshot"
sha256sum "$snapshot"

python --version
python -m pip check
python -B -m pytest -q -rs -p no:cacheprovider --basetemp "$scratch/full"
python -B -m pytest -q -rs -p no:cacheprovider --basetemp "$scratch/focused" \
  tests/test_scraping.py tests/test_abstract_rebuilder.py tests/test_scraper_config.py \
  tests/test_mixed_workflow.py tests/test_synthetic_demo.py

cp docs/m3_handoff/proposed_manifest_entry_wikipedia.csv "$scratch/manifest.csv"
for run in 1 2; do
  python -B -m src.scraping parse --snapshot "$snapshot" --sha256 "$digest" \
    --manifest "$scratch/manifest.csv" --out "$scratch/wiki-$run.csv"
  python -B -m src.synthetic_demo --project-root . --config config.yaml \
    --demo-root "$scratch/synthetic-$run"
  python -B -m src.mixed_workflow --project-root . --config config.yaml \
    --demo-root "$scratch/mixed-$run" --wikipedia-csv data/interim/wikipedia_universities.csv \
    --snapshot "$snapshot" --sha256 "$digest" --manifest "$scratch/manifest.csv"
done
cmp "$scratch/wiki-1.csv" "$scratch/wiki-2.csv"
diff -qr "$scratch/synthetic-1" "$scratch/synthetic-2"
diff -qr "$scratch/mixed-1" "$scratch/mixed-2"
git status --porcelain=v1 --untracked-files=all > "$scratch/status.after"
git ls-files -z -- data/raw demo/member3 | xargs -0 sha256sum > "$scratch/hashes.after"
cmp "$scratch/status.before" "$scratch/status.after"
cmp "$scratch/hashes.before" "$scratch/hashes.after"
```

The full suite reported **367 passed, 0 failed, 0 skipped**. The focused run reported **140 passed, 0 failed, 0 skipped**. `pip check` reported no broken requirements.

The pinned replay regression compares the CSV against the repository baseline as parsed values so that CSV checkout line endings do not affect the comparison. The synthetic workflow produced seven files per run, including its summary, listing the unsuffixed CSVs as synthetic. The mixed workflow produced seven files per run, with synthetic abstracts, topics and top terms. The targeted correction diff passes `git diff --check`; comparing to `main` also covers historical raw files and may flag their preserved CRLF or HTML whitespace.

## Integration interfaces

- `scraping.download_snapshot(*, project_root, raw_dir=None, session=None, pacer=None, now=None, settings=None) -> Snapshot`. Fetch requires the runtime environment variable `WIKIPEDIA_CONTACT_EMAIL`. The scraper reads `sources.wikipedia.url`, `api.timeout_seconds`, `api.max_retries`, `api.backoff_seconds` and `scraping.delay_seconds`. With the team config, a request has one attempt plus up to three retries. Spacing has a one-second floor. Set optional `scraping.max_retry_after_seconds` only if M6 approves an operational ceiling. `scraping.use_cache` has no effect on explicit `fetch` or `parse` commands. The CLI emits UTC logs. M6 coordinates shared logging integration.
- `scraping.load_verified_snapshot(path, *, expected_sha256, project_root, manifest_path=None) -> Snapshot`. The default registration path is `data/raw/MANIFEST.csv` under the supplied project root. The returned snapshot includes `source_url`, `sha256`, `retrieved_at_utc`, `provenance_status` and bytes. Keep the recorded UTC acquisition time on reuse. Use an explicit isolated manifest for acceptance; only supply an approved manifest as trusted context in production.
- `scraping.parse_snapshot(body, *, rel_path, source_url=PAGE_URL) -> (DataFrame, ParseReport)`. Verified call sites supply the snapshot's registered URL and relative path. Founding years are nullable and repeated source occurrences are preserved. Stable locators use `tableN/rowM` and `listN/itemM`.
- `raw_ref.canonical_raw_ref(file, locator) -> str`, `raw_ref.parse_raw_ref(value) -> (file, locator)`, and `raw_ref.occurrence_key(value, *, source_id) -> str`. The last checks non-null metadata against its enclosing record and canonicalizes join identity. Nullable extract IDs remain supported. The local adapter can be swapped for the shared M1 implementation after contract review.
- `abstract_rebuilder.rebuild_abstract(index) -> (text_or_none, status, reason)`, `reconstruct_abstracts(extracts)`, `expand_mapping(mapping, extracts, *, allow_missing_occurrences=False)`, `select_abstract(candidates, source_priority=None)`, `build_work_abstracts(expanded, reconstructed, source_priority=None)` and `validate_work_university(links, eligible_works=None, cleaned_universities=None)`. Pass real parent sets when M6 runs the production text stage. Mapping contributors join by occurrence and duplicate JSON keys fail at decode.
- `text_processing.normalize_name_for_matching(value)`, `tokenize(value, stopwords=None)`, `classify_occurrences(occurrences, compiled=None)` and `count_top_terms(links, work_abstracts, *, top_n=20, stopwords=DEFAULT_STOPWORDS)`. Keyword phrases stay within one field, and term frequencies count a work once per linked university. Demo `top_n` is five.
- `synthetic_demo.run(out_dir=None, *, project_root, config_path, demo_root)` and `mixed_workflow.run(real_wikipedia_csv, *, project_root, config_path, demo_root, snapshot=None, expected_sha256=None, manifest=None)`. Both require the authoritative config and an explicit isolated write root. The mixed workflow takes the manifest default from `paths.manifest`; only pass an explicit override from trusted acceptance or integration context. It compares all CSV values and order against replay before assigning the verified-offline label. Demo outputs are written only after the destinations for fixtures, CSVs, summaries, and staging pass preflight.

The correction commit changes `scraping.py`, `scraper_config.py`, `raw_ref.py`, `abstract_rebuilder.py`, `output_guard.py`, `synthetic_demo.py`, and `mixed_workflow.py` under `src/`, plus their focused tests and temporary-path fixtures under `tests/`.

## Shared follow-up

- M6 runs an ordinary Windows checkout under the approved attributes. Confirm the exact SHA-256 and size again before merge readiness.
- M6 registers the proposed Wikipedia row through the accepted M1 writer and coordinates the retirement of the legacy HTML and per-source manifest. The dated and legacy artifacts retain their tracked bytes.
- M1/M6 review the adapter against the shared serializer. M6 later runs the M3 interfaces with verified M2 inputs and eligible M5 links. M4 retains university matching and eligibility decisions. This correction round establishes offline reproduction and synthetic downstream behavior.
