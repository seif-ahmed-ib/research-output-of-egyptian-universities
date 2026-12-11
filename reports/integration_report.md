# Integration report

| merge | key | join and cardinality | input rows | output rows | matched | unmatched |
|---|---|---|---|---|---|---|
| OpenAlex × Crossref | Normalized DOI | Full outer; one-to-one | 65056 + 5208 | 65074 | 5190 | 59866 OpenAlex only; 18 Crossref only |
| Source contributors → works | Source + source ID → work ID | Many-to-one mapping | 70264 contributors + 65074 targets | 70264 | 70264 | 0 unmapped contributors |
| Affiliations → universities | Affiliation ROR ID | Many-to-one lookup; matched pairs emitted | 205157 affiliations + 72 universities | 89382 distinct pairs before dates | 89554 affiliations; 72 universities | 115603 affiliations; 0 universities |
| Universities ← Wikipedia groups | Accepted name decision → ROR ID | Left enrichment; zero or one accepted match per side | 72 ROR + 111 Wikipedia rows | 72 | 67 | 5 ROR; 44 Wikipedia rows without acceptance |

## Main merge (DOI)

| status | works |
|---|---|
| both sources | 5190 |
| OpenAlex only | 59866 |
| Crossref only | 18 |

Records without a DOI: OpenAlex 587, Crossref 0. They are kept and never matched to each other.

The DOI join validates one-to-one cardinality with pandas. The contributor mapping enforces unique source and source-ID pairs. The affiliation lookup checks uniqueness of the university dimension. Duplicate affiliations within a work collapse to a single work–university pair.

Affiliations with no ROR ID: 5011. Missing or out-of-scope ROR IDs never create a university link. The unmatched-affiliations CSV is the review subset and excludes recognized foreign affiliations.

The university matcher permits one accepted claim per ROR ID. Unlinked ROR records are retained with group Unknown, and may use the ROR founding year when a usable Wikipedia year is unavailable.

Crossref was collected by (a) affiliation ROR search and (b) lookup of a bounded set of OpenAlex DOIs. 'OpenAlex only' therefore does not prove a DOI is absent from Crossref, and 'Crossref only' covers only records whose publishers deposit ROR IDs.

## Field priority

| field | order |
|---|---|
| doi | openalex then crossref |
| title | openalex then crossref |
| raw_date | openalex then crossref |
| work_type | openalex then crossref |
| authorships | openalex then crossref |
| abstract_inverted_index | openalex then crossref |
| citation_count | openalex then crossref |
| topics | openalex |
| publisher | crossref then openalex |

Unmatched-affiliation review subset: 15170 rows (data/interim/unmatched_affiliations.csv).

## Statistics joins

| merge | key | join and cardinality | input rows | output rows | matched | unmatched |
|---|---|---|---|---|---|---|
| University links → publication years | work_id | Inner; many-to-one | 89382 links + 65074 right rows | 89382 | 89382 links; 65019 right rows | 0 links; 55 right rows |
| Year-linked pairs → university groups | university_id | Inner; many-to-one | 89382 links + 72 right rows | 89382 | 89382 links; 72 right rows | 0 links; 0 right rows |

A publication without a university link remains in works. Missing keys do not match; the release validator checks foreign keys before publishing.
