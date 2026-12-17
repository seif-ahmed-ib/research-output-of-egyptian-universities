<p align="center">
  <img src="docs/project-banner.svg" alt="Research Output of Egyptian Universities" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11">
  <img src="https://img.shields.io/badge/Data-Wrangling-247B7B?style=flat-square" alt="Data Wrangling">
  <img src="https://img.shields.io/badge/Project-23-475569?style=flat-square" alt="Project 23">
  <img src="https://img.shields.io/badge/Release-v1.0-B89B5E?style=flat-square" alt="Release v1.0">
</p>

<p align="center"><i>From raw scholarly data to reproducible research insights.</i></p>
<p align="center">
  <a href="#3-how-to-run">Getting Started</a> ·
  <a href="#6-figures">Research Findings</a> ·
  <a href="atlas_v3/GUIDE_AR.md">Research Atlas V3</a> ·
  <a href="docs/atlas-v3/README.md">Workspace Gallery</a> ·
  <a href="docs/FINAL_COMPLIANCE_AUDIT.md">Academic Evidence</a>
</p>

---


<!-- atlas-v3-portfolio -->
## Project at a glance

A reproducible scholarly-data pipeline and an offline interactive research atlas. The archived **2025 research corpus** contains:

| Unique publications | ROR-resolved institutions | Work–institution links | International publications | Partner countries and territories |
| :---: | :---: | :---: | :---: | :---: |
| **65,074** | **72** | **89,382** | **25,549 (39.3%)** | **186** |

**787** registered raw files · **11** published tables · **23/23** saved validation checks · **7** original research figures.

[Final dataset](data/final/works.csv) · [Data dictionary](data/final/data_dictionary.csv) · [Executed notebook](notebooks/Project23_Complete_Notebook.ipynb) · [Validation report](reports/validation_report.md)

The counts refer to the archived source snapshots and their selection rules, not all Egyptian research or a university quality ranking.

## Atlas V3 — interactive research explorer

<p align="center">
  <a href="docs/atlas-v3/screenshots/01-overview.png"><img src="docs/atlas-v3/screenshots/01-overview.png" alt="Atlas V3 research overview" width="100%"></a>
</p>

<table>
  <tr>
    <td align="center" width="50%"><b>University digital twin</b><br><a href="docs/atlas-v3/screenshots/03-digital-twin.png"><img src="docs/atlas-v3/screenshots/03-digital-twin.png" alt="3D research city" width="100%"></a></td>
    <td align="center" width="50%"><b>Research DNA</b><br><a href="docs/atlas-v3/screenshots/06-research-dna.png"><img src="docs/atlas-v3/screenshots/06-research-dna.png" alt="Publication provenance and lineage" width="100%"></a></td>
  </tr>
</table>

[Explore all eight workspaces](docs/atlas-v3/README.md) · [Run locally](#3-how-to-run) · [Technical notes](atlas_v3/INTEGRATION.md)

The screenshots show the saved research release after the December 2026 maintenance update. Atlas runs locally using the prebuilt static frontend and Python backend.

## 1. Question

### About the Project

An end-to-end academic data wrangling project focused on collecting, cleaning, integrating and analyzing the scholarly research output of Egyptian universities. Developed for DSC 412 — Data Wrangling, Project 23.

### Research Objectives

How many publications (article, review; 2025) did each Egyptian university produce, on which topics, and with which
countries? Universities are listed with their official Arabic and English names. Counts do not measure quality.

## 2. Sources

| Source | Access method | Contents and main defects |
| :--- | :--- | :--- |
| [ROR](https://ror.org/) | Data dump | Organization names, acronyms, relationships; nested JSON, missing Arabic names, broad education type |
| [OpenAlex](https://openalex.org/) | REST API | Publications, affiliations, inverted-index abstracts; cursor paging and nested data |
| [Crossref](https://www.crossref.org/) | REST API | DOI and publication metadata; nested dates and missing affiliations |
| [Wikipedia](https://en.wikipedia.org/wiki/List_of_universities_in_Egypt) | Cached web scraping | University groups and founding years; headings, footnotes and name variants |

Details: [reports/source_evaluation.md](reports/source_evaluation.md). Collection status: openalex: complete; crossref: complete; ror: complete; wikipedia: complete.
First recorded retrieval (UTC): 2026-11-29T15:48:14Z. For the historically imported ROR snapshot, the recorded timestamp is an estimate; see [source acquisition evidence](docs/SOURCE_ACQUISITION_EVIDENCE.md).

## Pipeline Architecture

```mermaid
flowchart TD
    ROR[ROR registry] --> RAW[Raw snapshots and manifest]
    WIKI[Wikipedia HTML] --> RAW
    OA[OpenAlex API] --> RAW
    CR[Crossref API] --> RAW
    RAW --> VERIFY[Verify SHA-256 and parse sources]
    VERIFY --> EXTRACT[Extract nested records]
    EXTRACT --> CLEAN[Clean and match]
    CLEAN --> TEXT[Dates and text processing]
    TEXT --> JOIN[DOI integration]
    JOIN --> TRANS[Transform and aggregate]
    TRANS --> FIG[Statistics, figures and profiling]
    FIG --> VAL[Validate and publish]
    VAL --> OUT[Final CSV tables and reports]
    OUT --> GUI[Egyptian Research Atlas]
    classDef source fill:#142D3A,stroke:#53C5BA,color:#F1F5F9
    classDef stage fill:#1E293B,stroke:#64748B,color:#F1F5F9
    classDef output fill:#263B38,stroke:#D4B478,color:#F1F5F9
    class ROR,WIKI,OA,CR source
    class RAW,VERIFY,EXTRACT,CLEAN,TEXT,JOIN,TRANS,FIG,VAL stage
    class OUT,GUI output
```

### Technology Stack

| Technology | Purpose |
| :--- | :--- |
| Python 3.11, Pandas & NumPy | Data processing |
| Requests; Beautiful Soup & lxml | API collection and HTML parsing |
| Python `difflib.SequenceMatcher` | Fuzzy name matching |
| Matplotlib | Official figures |
| PyYAML; Pytest | Configuration and tests |
| Local Python server; Next.js, React, Three.js | Research Atlas V3 |
| HTML/CSS/JS | Atlas 2.0 academic evidence interface |
| Git & Git LFS | Version control and large datasets |

### Repository Structure

```text
research-output-of-egyptian-universities/
|-- data/       raw/ · interim/ · rejected/ · final/
|-- src/        Python pipeline and validation
|-- reports/    Quality evidence and figures/
|-- docs/       Academic audit, requirements and guides
|-- atlas_v3/   Atlas V3 source and offline frontend
|-- gui/        Atlas 2.0 interface and shared backend
|-- tests/      Automated tests
|-- logs/       Execution and verification evidence
|-- notebooks/  Exploratory notebooks
|-- config.yaml
|-- requirements.txt
|-- dashboard.py
|-- START_ATLAS_V3.bat
|-- START_DASHBOARD.bat
`-- README.md
```


## 3. How to run

Python 3.11 and Git LFS are recommended for the verified release.

### Environment Setup — Windows CMD

Install Git and Git LFS before cloning the repository.

```cmd
git lfs install
git clone https://github.com/seif-ahmed-ib/research-output-of-egyptian-universities.git
cd research-output-of-egyptian-universities
git lfs pull
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
```

### Run and Verify

```cmd
python -m pytest -q
python -m src.pipeline stage verify_raw
python -m src.pipeline trace --random 3 --seed 5
```

For a full offline reproduction, run `python -m src.pipeline` in a separate checkout or copy. It regenerates processed data, reports and the README; it is not required to open the saved Atlas release.

The pipeline runs offline from `data/raw`, checking every SHA-256 against `data/raw/MANIFEST.csv`. Configuration: [config.yaml](config.yaml). For optional new collection, create a local `.env` from [the example](.env.example) with an OpenAlex key and contact email; never commit credentials. Use `python -m src.pipeline collect` or `python -m src.pipeline collect --sample 10` for the optional sample. Do not recollect to reproduce the archived release.

### Egyptian Research Atlas V3 (recommended)

After environment setup, run from the repository root:

```cmd
START_ATLAS_V3.bat
```

Open [localhost:3040](http://127.0.0.1:3040/). Atlas V3 includes the research overview, pipeline evidence, interactive 3D university city, collaboration network, Python wrangling laboratory, research DNA, quality evidence and defense mode. The prebuilt frontend runs offline with the local Python backend; Node.js is only needed to rebuild the frontend.

The V3 startup guard compares SHA-256 hashes of the current release inputs to the bundled snapshot. Start with the archived release files. If the files have been regenerated or changed, the guard may require rebuilding the snapshot and frontend. Do not bypass the guard.

[Arabic V3 guide](atlas_v3/GUIDE_AR.md) · [V3 technical notes](atlas_v3/INTEGRATION.md) · [Executed project notebook](notebooks/Project23_Complete_Notebook.ipynb)

#### Atlas 2.0 (alternate academic evidence interface)

```cmd
START_DASHBOARD.bat
```

Open [localhost:8766](http://127.0.0.1:8766/) for the earlier research and academic evidence interface. Its Python backend is also used by V3.

[Arabic V2 guide](docs/atlas-v2/GUI_README_AR.md) · [V2 overview](docs/atlas-v2/gui_screenshots/13-overview-1366x768.png) · [Academic evidence](docs/atlas-v2/gui_screenshots/08-compliance-1920x1080.png)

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

### Meet the Team

Six assigned roles. One research pipeline. These roles describe assigned responsibilities, not verified individual authorship. The original branch history and academic audit document available contribution evidence.

| member | role | files |
|---|---|---|
| [1. Ahmed](https://github.com/ahmedsalah1461966-alt) | files and profiling | `src/files.py`, `src/profiling.py` |
| [2. Abu Bakr](https://github.com/abobakerkamel) | APIs and integration | `src/api.py`, `src/collect.py`, `src/integration.py` |
| [3. Samira](https://github.com/samirahazem7-ai) | scraping and text | `src/scraping.py`, `src/abstract_rebuilder.py`, `src/text_processing.py` |
| [4. Rawda](https://github.com/slmyhsn478-netizen) | cleaning and matching | `src/cleaning.py`, `manual_matches.csv` |
| [5. Mohamed](https://github.com/Mosayed004) | dates, transformation, figures | `src/dates.py`, `src/transformation.py`, `src/visualization.py` |
| [6. Seif](https://github.com/seif-ahmed-ib) | validation and publishing | `src/pipeline.py`, `src/validation.py`, `src/publishing.py`, `src/provenance.py`, `src/common.py`, `src/logging_utils.py`, `config.yaml` |

### Project Status

The original computational release passed 63 automated tests, 23 validation checks and offline reproduction of all 11 final tables. A subsequent fresh GitHub checkout also passed 63 tests and raw/LFS integrity checks. The Atlas 2.0 redesign subsequently recorded 65 passing automated tests (see GUI QA). These are historical verification results, not live CI results or guaranteed grades. The defense version is preserved by the `v1.0-defense` Git tag.

The December 17, 2026 maintenance update ([commit `b3c3593`](https://github.com/seif-ahmed-ib/research-output-of-egyptian-universities/commit/b3c35933c1dd8237531ea9d2320b3afbd023df2a)) recorded 65 passing Python tests, no raw-manifest integrity errors, a successful TypeScript check and production build, and zero known vulnerabilities in the local pnpm audit. GitHub subsequently showed zero open Dependabot alerts. These are dated verification results, not a guarantee of future security.

- [Final compliance audit](docs/FINAL_COMPLIANCE_AUDIT.md) · [109-item evidence matrix](docs/REQUIREMENTS_TRACEABILITY_MATRIX.csv)
- [Verification log](logs/final_verification.log) · [Atlas 2.0 QA](docs/atlas-v2/GUI_QA.md)
- [Submission checklist](docs/FINAL_SUBMISSION_CHECKLIST.md) · [Egyptian Arabic defense guide](docs/TEAM_MEMBER_DEFENSE_GUIDE_AR.md)

Academic and administrative evidence remains incomplete; see the audit for the historical source acquisition, assigned study parameter, contribution evidence and cover sheet limitations.

---

<p align="center">
  <b>Collect. Refine. Connect. Understand.</b><br>
  <sub>Data Wrangling · Project 23 · Egyptian Universities</sub>
</p>
