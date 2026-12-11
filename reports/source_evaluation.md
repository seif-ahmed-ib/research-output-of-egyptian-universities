# Source evaluation

## ROR data dump (Zenodo)

- Link: https://zenodo.org/records/24378467
- Reliability: High: community-run registry with persistent IDs
- Readability: JSON in a zip; nested names, locations and relationships
- Cleanliness (known defects): Arabic names missing for some organizations; education type also covers non-universities
- Longevity: High: versioned releases archived on Zenodo
- This release: 1 raw files, 152297 raw records, run status **complete**, retrieved 2026-11-29T15:48:14Z.

## OpenAlex works API

- Link: https://api.openalex.org/works
- Reliability: Good: open index, automatic affiliation matching can be wrong
- Readability: Cursor-paged JSON; deeply nested; abstracts as word positions
- Cleanliness (known defects): Dates may default to 1 January; lists truncated beyond 100 authors; affiliations missing
- Longevity: Good: needs a free API key, usage-metered
- This release: 651 raw files, 65056 raw records, run status **complete**, retrieved 2026-12-10T18:44:59Z.

## Crossref REST API

- Link: https://api.crossref.org/works
- Reliability: Good for DOI metadata, which publishers deposit themselves
- Readability: Cursor-paged JSON; dates as nested lists; JATS abstracts
- Cleanliness (known defects): Affiliations and ROR IDs often absent; abstracts often absent
- Longevity: High: DOI registration agency
- This release: 130 raw files, 5267 raw records, run status **complete**, retrieved 2026-12-10T19:04:18Z.

## Wikipedia list of universities in Egypt

- Link: https://en.wikipedia.org/wiki/List_of_universities_in_Egypt
- Reliability: Moderate: crowd-edited
- Readability: HTML tables; group given by section heading
- Cleanliness (known defects): Footnote markers, name variants, missing founding years
- Longevity: Moderate: layout can change; one cached snapshot is used
- This release: 1 raw files, 111 raw records, run status **complete**, retrieved 2026-12-01T18:34:47Z.

## If a source stops working

Use an equivalent source with the same kinds of defects (for example DOAJ or Semantic Scholar for works) and record the change here, as the course rules require.
