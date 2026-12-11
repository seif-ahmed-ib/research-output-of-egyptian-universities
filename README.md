# Project 23 - Research Output of Egyptian Universities


## 1. Question
How many publications (article, review; 2025) did each Egyptian university produce, on which topics, and with which
countries? Universities are listed with their official Arabic and English names. Counts do not measure quality.

## 2. Sources
| source | contents | main defects |
|---|---|---|
| ROR data dump | organization registry with names, acronyms, relationships | nested JSON; some Arabic names missing; "education" is wider than "university" |
| OpenAlex works API and Crossref API | publications, authors, affiliations, abstracts | cursor paging; deep nesting; abstracts as word positions; nested date lists; missing affiliations |
| Wikipedia list of universities in Egypt | names, founding years, public/national/private group | group only in section headings; footnotes; name variants |

Details: [reports/source_evaluation.md](reports/source_evaluation.md). Collection status: openalex: complete; crossref: complete; ror: complete; wikipedia: complete.
First retrieval (UTC): 2026-11-29T15:48:14Z.

## 3. How to run
Python 3.11 or newer.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m src.pipeline
```

The last command is the whole pipeline. It runs offline from `data/raw`, first checking every SHA-256 against
`data/raw/MANIFEST.csv`. Collecting new data needs a free OpenAlex key and a contact e-mail in `.env`
(see `.env.example`), then `python -m src.pipeline collect`. A 10-record download: `python -m src.pipeline collect --sample 10`.
Trace final rows to the raw files: `python -m src.pipeline trace --random 3`.

## 4. Row counts
| source | raw records | rejected | accepted |
|---|---|---|---|
| openalex | 65056 | 0 | 65056 |
| crossref | 5267 | 59 | 5208 |
| Wikipedia names (43 unmatched, 0 to review) | 111 | 1 | 67 |

65074 works after the DOI merge (5190 merged pairs), 0 rejected on dates, **65074 final works**.

ROR: 152297 organizations in the dump, 293 Egyptian, 221 excluded as non-universities, 72 universities. Every rejected record is in `data/rejected/` with its reason, and
`reports/row_count_reconciliation.csv` balances each step to zero.

| final table | rows | columns |
|---|---|---|
| country_collaboration_stats | 186 | 2 |
| data_dictionary | 47 | 11 |
| row_lineage | 70457 | 10 |
| universities | 72 | 8 |
| university_group_stats | 4 | 2 |
| university_top_terms | 1080 | 3 |
| university_yearly_stats | 72 | 3 |
| work_country | 54625 | 2 |
| work_topic | 86802 | 2 |
| work_university | 89382 | 2 |
| works | 65074 | 13 |

## 5. Key cleaning decisions
1. **DOIs** are lowercased, stripped of URL prefixes and checked by pattern, so both sources share one key. An invalid DOI becomes empty; the record stays.
2. **Missing values are not invented.** Missing citations stay empty (not zero), missing abstracts stay empty, unknown groups are `Unknown`.
3. **Duplicates** inside a source (same ID or DOI) keep the most complete record, which inherits every affiliation and raw reference.
4. **University matching** goes exact, normalized (Arabic letters and "Al/El" unified), alias, acronym, then fuzzy with threshold 90 and margin 5. A fuzzy match is refused when the ROR name has place words the Wikipedia name lacks ("Damanhour National" is not "Mansoura National"), and "National University of X" is never linked to "X University" (separate institutions). An abbreviation shared by several Wikipedia rows is ignored, and when two rows claim one ROR record the strongest method wins. 0 names await review and 43 are unmatched (`data/interim/university_matching.csv`).
5. **Universities** are active Egyptian ROR organizations of type education that are named as a university. Hospitals and research centres are not promoted to their parent university.
6. **Crossref-only works** are kept only with an Egyptian university ROR in an author affiliation; a funder match is not authorship.
7. **Dates** keep their real precision (year, month or day) and works outside 2025 are rejected.

## 6. Figures
- **01** ([figure](reports/figures/01.png)): Cairo University has the most works in 2025 (9290). The single-year points compare institutions; a time trend cannot be inferred.
- **02** ([figure](reports/figures/02.png)): SA is the most frequent partner, on 12129 works (18.6% of all 65074 works in the dataset).
- **03** ([figure](reports/figures/03.png)): Public: 61527, Private: 7860, National: 2003, Unknown: 839. A work with authors in two groups appears in both bars, so bars do not add up to the total.
- **04** ([figure](reports/figures/04.png)): 'publisher' is the least complete column after cleaning (24.5% missing). Cleaning does not fill source values it cannot verify.
- **05** ([figure](reports/figures/05.png)): Median citations: 1 before (65056 records) and 1 after (65056 records). The observed numeric distributions are identical.
- **06** ([figure](reports/figures/06.png)): openalex only: 59866, both: 5190, crossref only: 18. Crossref was queried by affiliation ROR and by a bounded DOI lookup, so this is not full coverage.

## 7. Limitations
- Universities in the final list: 72. The corpus holds only article, review published in 2025 that the sources link to these ROR IDs.
- The single-year window supports institutional comparison only. Confirm the instructor-assigned date window before submission. A work affiliated with several universities contributes once to each relevant institutional series.
- Arabic labels missing in ROR may be enriched from official sources with evidence in `university_arabic_names.csv`. Collaboration counts use two-letter source codes, including the user-assigned `XK`.
- Affiliation matching in OpenAlex is automatic and can be wrong or missing. List results show at most 100 authors per work.
- OpenAlex may report 1 January when only the year is known.
- Crossref was searched by affiliation ROR (few publishers deposit it) and by DOI lookup (limit: 5000), so the merge figure is not a measure of either source's coverage.
- Citation counts are a snapshot, and OpenAlex and Crossref count differently; they are never added together.
- Topics are simple keyword tags. Publication counts are not a quality ranking.

## 8. Team roles
| member | role | files |
|---|---|---|
| 1. Ahmed | files and profiling | `src/files.py`, `src/profiling.py` |
| 2. Abu Bakr | APIs and integration | `src/api.py`, `src/collect.py`, `src/integration.py` |
| 3. Samira | scraping and text | `src/scraping.py`, `src/abstract_rebuilder.py`, `src/text_processing.py` |
| 4. Rawda | cleaning and matching | `src/cleaning.py`, `manual_matches.csv` |
| 5. Mohamed | dates, transformation, figures | `src/dates.py`, `src/transformation.py`, `src/visualization.py` |
| 6. Seif | validation and publishing | `src/pipeline.py`, `src/validation.py`, `src/publishing.py`, `src/provenance.py`, `src/common.py`, `src/logging_utils.py`, `config.yaml` |
