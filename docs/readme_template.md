# Project 23 - Research Output of Egyptian Universities

{{banner}}
## 1. Question
How many publications ({{types}}; {{window}}) did each Egyptian university produce, on which topics, and with which
countries? Universities are listed with their official Arabic and English names. Counts do not measure quality.

## 2. Sources
| source | contents | main defects |
|---|---|---|
| ROR data dump | organization registry with names, acronyms, relationships | nested JSON; some Arabic names missing; "education" is wider than "university" |
| OpenAlex works API and Crossref API | publications, authors, affiliations, abstracts | cursor paging; deep nesting; abstracts as word positions; nested date lists; missing affiliations |
| Wikipedia list of universities in Egypt | names, founding years, public/national/private group | group only in section headings; footnotes; name variants |

Details: [reports/source_evaluation.md](reports/source_evaluation.md). Collection status: {{status}}.
First retrieval (UTC): {{retrieved}}.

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
{{counts}}

{{works_line}} Every rejected record is in `data/rejected/` with its reason, and
`reports/row_count_reconciliation.csv` balances each step to zero.

{{sizes}}

## 5. Key cleaning decisions
1. **DOIs** are lowercased, stripped of URL prefixes and checked by pattern, so both sources share one key. An invalid DOI becomes empty; the record stays.
2. **Missing values are not invented.** Missing citations stay empty (not zero), missing abstracts stay empty, unknown groups are `Unknown`.
3. **Duplicates** inside a source (same ID or DOI) keep the most complete record, which inherits every affiliation and raw reference.
4. **University matching** goes exact, normalized (Arabic letters and "Al/El" unified), alias, acronym, then fuzzy with threshold {{threshold}} and margin {{margin}}. A fuzzy match is refused when the ROR name has place words the Wikipedia name lacks ("Damanhour National" is not "Mansoura National"), and "National University of X" is never linked to "X University" (separate institutions). An abbreviation shared by several Wikipedia rows is ignored, and when two rows claim one ROR record the strongest method wins. {{review_count}} names await review and {{unmatched_count}} are unmatched (`data/interim/university_matching.csv`).
5. **Universities** are active Egyptian ROR organizations of type education that are named as a university. Hospitals and research centres are not promoted to their parent university.
6. **Crossref-only works** are kept only with an Egyptian university ROR in an author affiliation; a funder match is not authorship.
7. **Dates** keep their real precision (year, month or day) and works outside {{window}} are rejected.

## 6. Figures
{{figures}}

## 7. Limitations
- Universities in the final list: {{universities}}. The corpus holds only {{types}} published in {{window}} that the sources link to these ROR IDs.
- {{window_note}} A work affiliated with several universities contributes once to each relevant institutional series.
- Arabic labels missing in ROR may be enriched from official sources with evidence in `university_arabic_names.csv`. Collaboration counts use two-letter source codes, including the user-assigned `XK`.
- Affiliation matching in OpenAlex is automatic and can be wrong or missing. List results show at most 100 authors per work.
- OpenAlex may report 1 January when only the year is known.
- Crossref was searched by affiliation ROR (few publishers deposit it) and by DOI lookup (limit: {{lookup_limit}}), so the merge figure is not a measure of either source's coverage.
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
