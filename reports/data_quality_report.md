# Data quality report

All numbers below are computed by `src/profiling.py`.

## ROR (Egyptian organizations)

Rows: 293. Columns: 12. Repeated `ror_id` values: 0.

| column | missing | missing % | distinct |
|---|---|---|---|
| ror_id | 0 | 0.0 | 293 |
| name_ar | 127 | 43.3 | 166 |
| name_en | 0 | 0.0 | 293 |
| aliases | 96 | 32.8 | 197 |
| acronyms | 125 | 42.7 | 166 |
| former_names | 292 | 99.7 | 1 |
| country_code | 0 | 0.0 | 1 |
| organization_type | 0 | 0.0 | 16 |
| status | 0 | 0.0 | 3 |
| established | 40 | 13.7 | 88 |
| relationships | 238 | 81.2 | 51 |
| raw_ref | 0 | 0.0 | 293 |

## Wikipedia universities

Rows: 111. Columns: 7. Repeated `name` values: 0.

| column | missing | missing % | distinct |
|---|---|---|---|
| name | 0 | 0.0 | 111 |
| abbreviation | 8 | 7.2 | 98 |
| founding_year | 0 | 0.0 | 37 |
| group | 0 | 0.0 | 3 |
| section | 0 | 0.0 | 3 |
| source_url | 0 | 0.0 | 60 |
| raw_ref | 0 | 0.0 | 111 |

## OpenAlex (extracted)

Rows: 65056. Columns: 14. Repeated `source_id` values: 0.

| column | missing | missing % | distinct |
|---|---|---|---|
| source | 0 | 0.0 | 1 |
| source_id | 0 | 0.0 | 65056 |
| doi | 587 | 0.9 | 64469 |
| title | 0 | 0.0 | 64956 |
| raw_date | 0 | 0.0 | 365 |
| work_type | 0 | 0.0 | 2 |
| authorships | 0 | 0.0 | 61347 |
| institutions | 0 | 0.0 | 34528 |
| countries | 0 | 0.0 | 4698 |
| abstract_inverted_index | 9518 | 14.6 | 55466 |
| citation_count | 0 | 0.0 | 203 |
| topics | 26 | 0.0 | 44906 |
| publisher | 17221 | 26.5 | 1573 |
| raw_ref | 0 | 0.0 | 65056 |

citation_count: min 0, median 1, max 1844, invalid values 0.

## Crossref (extracted)

Rows: 5267. Columns: 14. Repeated `source_id` values: 54.

| column | missing | missing % | distinct |
|---|---|---|---|
| source | 0 | 0.0 | 1 |
| source_id | 0 | 0.0 | 5213 |
| doi | 0 | 0.0 | 5213 |
| title | 0 | 0.0 | 5209 |
| raw_date | 0 | 0.0 | 393 |
| work_type | 0 | 0.0 | 2 |
| authorships | 14 | 0.3 | 5176 |
| institutions | 4173 | 79.2 | 1031 |
| countries | 5011 | 95.1 | 77 |
| abstract_inverted_index | 3359 | 63.8 | 1853 |
| citation_count | 0 | 0.0 | 73 |
| topics | 5267 | 100.0 | 0 |
| publisher | 2 | 0.0 | 404 |
| raw_ref | 0 | 0.0 | 5267 |

citation_count: min 0, median 0, max 402, invalid values 0.

## OpenAlex (cleaned)

Rows: 65056. Columns: 16. Repeated `source_id` values: 0.

| column | missing | missing % | distinct |
|---|---|---|---|
| source | 0 | 0.0 | 1 |
| source_id | 0 | 0.0 | 65056 |
| doi | 587 | 0.9 | 64469 |
| title | 0 | 0.0 | 64956 |
| raw_date | 0 | 0.0 | 365 |
| work_type | 0 | 0.0 | 2 |
| authorships | 0 | 0.0 | 61347 |
| institutions | 0 | 0.0 | 65056 |
| countries | 0 | 0.0 | 4698 |
| abstract_inverted_index | 9518 | 14.6 | 55466 |
| citation_count | 0 | 0.0 | 203 |
| topics | 26 | 0.0 | 44906 |
| publisher | 17221 | 26.5 | 1573 |
| raw_ref | 0 | 0.0 | 65056 |
| contributor_source_ids | 0 | 0.0 | 65056 |
| contributor_raw_refs | 0 | 0.0 | 65056 |

citation_count: min 0, median 1, max 1844, invalid values 0.

## Crossref (cleaned)

Rows: 5208. Columns: 16. Repeated `source_id` values: 0.

| column | missing | missing % | distinct |
|---|---|---|---|
| source | 0 | 0.0 | 1 |
| source_id | 0 | 0.0 | 5208 |
| doi | 0 | 0.0 | 5208 |
| title | 0 | 0.0 | 5204 |
| raw_date | 0 | 0.0 | 393 |
| work_type | 0 | 0.0 | 2 |
| authorships | 14 | 0.3 | 5171 |
| institutions | 4165 | 80.0 | 1043 |
| countries | 5002 | 96.0 | 77 |
| abstract_inverted_index | 3354 | 64.4 | 1850 |
| citation_count | 0 | 0.0 | 73 |
| topics | 5208 | 100.0 | 0 |
| publisher | 2 | 0.0 | 404 |
| raw_ref | 0 | 0.0 | 5208 |
| contributor_source_ids | 0 | 0.0 | 5208 |
| contributor_raw_refs | 0 | 0.0 | 5208 |

citation_count: min 0, median 0, max 402, invalid values 0.

## Rejected records by reason

| reason | rows |
|---|---|
| duplicate_source_id | 54 |
| no_verified_egyptian_university_author_affiliation | 5 |

## Publication years

| year | works |
|---|---|
| 2025 | 65074 |

![years](figures/quality_years.png)
