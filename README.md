
<p align="center">
  <img src="docs/project-banner.svg" alt="Research Output of Egyptian Universities" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Data-Wrangling-247B7B?style=flat-square" alt="Data Wrangling">
  <img src="https://img.shields.io/badge/Project-23-475569?style=flat-square" alt="Project 23">
  <img src="https://img.shields.io/badge/Status-In%20Development-B89B5E?style=flat-square" alt="Project Status">
</p>

<p align="center">
  <i>From raw scholarly data to reproducible research insights.</i>
</p>

---

## About the Project

An end-to-end data wrangling project focused on collecting,
cleaning, integrating, and analyzing the scholarly research
output of Egyptian universities.

Developed as Project 23 for the Data Wrangling course by
a team of six members, each contributing to a distinct
stage of a reproducible research data pipeline.

## Research Objectives

- Collect research metadata from multiple public data sources.
- Standardize university identities and publication records.
- Integrate scholarly datasets using DOI and ROR identifiers.
- Explore publication trends and international collaboration.
- Analyze university groups and research topics.
- Produce validated datasets, visualizations, and reproducible reports.

## Data Sources

| Source | Data | Access Method |
| :--- | :--- | :--- |
| [ROR](https://ror.org/) | Research organization identities | Data Dump |
| [OpenAlex](https://openalex.org/) | Scholarly works, affiliations, and abstracts | REST API |
| [Crossref](https://www.crossref.org/) | DOI and publication metadata | REST API |
| [Wikipedia](https://en.wikipedia.org/wiki/List_of_universities_in_Egypt) | University classifications and founding years | Web Scraping |

## Pipeline Architecture

```mermaid
flowchart TD
    ROR[ROR] --> COL[Data Collection]
    OA[OpenAlex] --> COL
    CR[Crossref] --> COL
    WIKI[Wikipedia] --> COL

    COL --> RAW[Raw Data Snapshots]
    RAW --> TXT[Text Processing]
    RAW --> CLEAN[Data Cleaning]
    TXT --> INT[Data Integration]
    CLEAN --> INT
    INT --> TRANS[Transformation]
    TRANS --> VAL[Validation]
    VAL --> PUB[Publishing]
    PUB --> OUT[Final Datasets and Reports]

    classDef source fill:#142D3A,stroke:#53C5BA,color:#F1F5F9
    classDef stage fill:#1E293B,stroke:#64748B,color:#F1F5F9
    classDef output fill:#263B38,stroke:#D4B478,color:#F1F5F9

    class ROR,OA,CR,WIKI source
    class COL,RAW,TXT,CLEAN,INT,TRANS,VAL stage
    class PUB,OUT output
```

The diagram represents the planned high-level workflow.
Detailed stage dependencies are defined in the team plan
and shared data contracts.

## Technology Stack

| Technology | Purpose |
| :--- | :--- |
| Python 3.11 | Core development |
| Pandas & NumPy | Data processing and transformation |
| Requests | API communication |
| Beautiful Soup & lxml | Web scraping |
| RapidFuzz | University name matching |
| Matplotlib | Data visualization |
| PyYAML | Centralized configuration |
| Pytest | Automated testing |
| Git & GitHub | Version control and collaboration |

## Repository Structure

```text
research-output-of-egyptian-universities/
|
|-- data/
|   |-- raw/
|   |-- interim/
|   |-- rejected/
|   `-- final/
|
|-- src/
|-- docs/
|-- reports/
|   `-- figures/
|-- tests/
|-- logs/
|-- notebooks/
|-- demo/
|
|-- config.yaml
|-- requirements.txt
|-- .env.example
|-- .gitignore
`-- README.md
```

| Directory | Purpose |
| :--- | :--- |
| `data/raw/` | Original, unmodified data snapshots |
| `data/interim/` | Intermediate processed datasets |
| `data/rejected/` | Rejected records with documented reasons |
| `data/final/` | Validated final datasets |
| `src/` | Python implementation |
| `docs/` | Shared contracts and documentation |
| `reports/` | Quality reports and visualizations |
| `tests/` | Automated tests |
| `logs/` | Execution logs |
| `notebooks/` | Exploratory analysis |
| `demo/` | Synthetic demonstration data |

## Meet the Team

Six members. Complementary expertise. One research pipeline.

| Phase | Team Member | Responsibility |
| :---: | :--- | :--- |
| 01 | [@ahmedsalah1461966-alt](https://github.com/ahmedsalah1461966-alt) | Files & Profiling |
| 02 | [@abobakerkamel](https://github.com/abobakerkamel) | API & Integration |
| 03 | [@samirahazem7-ai](https://github.com/samirahazem7-ai) | Scraping & Text Processing |
| 04 | [@slmyhsn478-netizen](https://github.com/slmyhsn478-netizen) | Data Cleaning |
| 05 | [@Mosayed004](https://github.com/Mosayed004) | Transformation & Visualization |
| 06 | [@seif-ahmed-ib](https://github.com/seif-ahmed-ib) | Validation & Publishing — Team Leader |

## Getting Started

### Environment Setup — Windows CMD

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
```

### Configuration

Project settings are centralized in [config.yaml](config.yaml).

Shared schemas and dataset interfaces are documented in
[Data Contracts](docs/data_contracts.md).

Credentials must be stored locally and must never be
committed to the repository.

### Automated Testing

```cmd
python -m pytest -v
```

The shared logging module has passed all ten automated
unit tests during local development.

## Team Workflow

- Work on the assigned feature branch.
- Synchronize with `main` before starting new work.
- Follow the shared configuration and data contracts.
- Use meaningful commits and pull requests.
- Never commit credentials or virtual environments.
- Coordinate before uploading large datasets.
- Preserve original raw data snapshots.

## Project Status

- [x] Project foundation and repository setup
- [x] Shared configuration and dependencies
- [x] Initial data contracts
- [x] Shared UTC logging and unit tests
- [ ] Data collection and profiling
- [ ] Text processing and data cleaning
- [ ] Data integration and transformation
- [ ] Visualization and validation
- [ ] Pipeline orchestration
- [ ] Provenance and final publishing
- [ ] End-to-end reproducibility testing

The project is currently under active development.
Collection scope and source-specific schemas remain
subject to confirmation against real data.

Research findings, final figures, validation reports,
execution instructions, and limitations will be added
after implementation.

---

<p align="center">
  <b>Collect. Refine. Connect. Understand.</b>
  <br>
  <sub>Data Wrangling · Project 23 · Egyptian Universities</sub>
</p>
