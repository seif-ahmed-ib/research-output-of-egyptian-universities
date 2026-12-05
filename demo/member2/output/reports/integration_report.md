# Member 2 Integration Report

- Dataset mode: **synthetic**
- Work ID policy: `sha256-16-v1-provisional`
- Join: outer one-to-one on non-null normalized DOI; null DOI rows remain source-only.
- Unified citation metric: OpenAlex only; Crossref counts are retained in source evidence.

## DOI merge cardinality

| Metric | Count |
|---|---:|
| Cleaned OpenAlex rows | 3 |
| Cleaned Crossref rows | 3 |
| Both sources | 1 |
| OpenAlex only | 2 |
| Crossref only | 2 |
| Integrated works | 5 |
| Source mapping rows | 6 |
| Expected works (left + right - both) | 5 |
| Cardinality inflation | 0 |

Observed DOI match rate (OpenAlex denominator): 1/3 = 33.33%.
Observed DOI match rate (Crossref denominator): 1/3 = 33.33%.
These rates describe only the observed collection strategy; they are not global coverage claims.

## Institution resolution

- Resolved Egyptian affiliation occurrences: 2
- Unmatched Egyptian/unknown-country occurrences: 1
- Known foreign affiliation occurrences retained: 0
- Duplicate contributor mappings added: 0
- True rejects ignored (not mapped): 0

## Field priority

- `title`: openalex → crossref
- `raw_date`: openalex → crossref
- `work_type`: openalex → crossref
- `abstract_inverted_index`: openalex → crossref
- `topics`: openalex → crossref
- `publisher`: crossref → openalex

## Limitations

- Generated synthetic fixture; no research finding or API evidence.

> Non-real data: this report is not evidence of final research findings.
