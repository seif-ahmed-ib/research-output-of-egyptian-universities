# Source acquisition evidence

## Saved release and history

- **ROR.** The manifest records 152,297 organizations from the versioned Zenodo ZIP. It identifies the archive as an earlier download and explicitly labels its retrieval time, 2026-11-29 15:48:14 UTC, as an estimate. The team repository contains the same release ZIP path in commit `7d1d3e7` dated 2026-11-30. The local import run metadata was recorded on 2026-12-10. The earlier HTTP retrieval is not independently timestamped. [Versioned ROR deposit](https://zenodo.org/records/24378467).
- **Wikipedia.** The manifest records 111 parsed rows from `list_of_universities_in_egypt__20261201T183447Z.html` at 2026-12-01 18:34:47 UTC. Commit `1e29982` added the timestamped archive path on 2026-12-01. The importer’s 2026-12-10 run record links this saved file to the public URL. Git blob checks matched both authoritative ROR and Wikipedia files with their tracked copies at sibling HEAD. These artifacts establish what was kept and when it was registered. They do not establish the historical robots response, User-Agent, actual request spacing or which client downloaded it. [Wikipedia source page](https://en.wikipedia.org/wiki/List_of_universities_in_Egypt).
- **OpenAlex and Crossref.** The independent verifier checked 651 and 130 registered payloads respectively, plus four collection-run metadata files in total. OpenAlex had 65,056 saved records and Crossref had 5,267 prior to cleaning. The manifest pins all 787 payload hashes and the replay validated their contents without network access.

## Current implementation and controlled demonstration

`src/scraping.py` checks the robots policy with the same User-Agent used to fetch the page. `src/api.py` supplies the contact identifier and timeout and enforces a minimum request interval. The scraper registers a hashed snapshot and returns from the cache on the next invocation. These are properties of the current code.

The isolated demonstration invokes the actual scraper and HTTP client with a simulated clock and transport, a public-shaped HTML fixture and a dummy contact. It checks that robots is consulted first, the configured timeout and one-second minimum reach the transport, the two requests are the only requests across two invocations, the exact page bytes survive, and the manifest verifies. A separate regression demonstrates that a robots denial prevents the article request.

```cmd
.venv\Scripts\python.exe -m pytest -q -k "controlled_acquisition_demo or robots_disallow"
```

The tests use pytest temporary directories and no credentials. If the examiner requests actual acquisition, obtain approval and use the scheduled isolated example with the team’s own credentials. `collect --sample 10` targets OpenAlex and Crossref and saves into `sample_run`. The controlled demonstration supports the current code only. Treat acceptance of the older saved imports as an instructor decision.

## Study window

The course specification requires a unique assigned parameter on page 2. The Project 23 description on page 26 and the cover sheet do not state this team’s assigned dates. The two API run records and `config.yaml` agree on 2025. The team should retain this observed scope until the instructor confirms the personal twist. A single year supports comparisons across institutions within 2025.
