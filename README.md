# Research Output of Egyptian Universities

## Project Overview

- Project Number: 23
- Course: Data Wrangling
- Language: Python 3.11.x
- Team Size: 6 members
- Status: In Development

## Objective

Collect, clean, integrate, transform, validate, and analyze research output data from Egyptian universities.

## Data Sources

- ROR
- OpenAlex
- Crossref
- Wikipedia

## Team Roles

- Member 1: Files and Profiling
- Member 2: API and Integration
- Member 3: Scraping and Text Processing
- Member 4: Data Cleaning
- Member 5: Transformation and Visualization
- Member 6: Validation and Publishing - Team Leader

## Project Structure

- src/: Python source code
- docs/: Shared data contracts
- data/raw/: Original data snapshots
- data/interim/: Intermediate datasets
- data/rejected/: Rejected records
- data/final/: Validated final datasets
- reports/: Reports and figures
- tests/: Automated tests
- logs/: Execution logs
- notebooks/: Data exploration
- demo/: Synthetic demonstration data

## Environment Setup - Windows CMD

    py -3.11 -m venv .venv
    .venv\Scripts\activate.bat
    python -m pip install -r requirements.txt
    python -m pip check

## Team Workflow

- Use the shared project structure.
- Work on your assigned feature branch.
- Do not push directly to main after initial setup.
- Use meaningful commits.
- Submit pull requests for review.
- Follow config.yaml and docs/data_contracts.md.
- Never commit credentials or virtual environments.
- Coordinate before uploading large datasets.
- Do not modify original raw data snapshots.

## Current Status

Initial project foundation is being prepared.
Data collection scope and detailed schemas require team approval.
No research results have been produced yet.

Final documentation, execution commands, results, figures, validation reports, and limitations will be added after implementation.
