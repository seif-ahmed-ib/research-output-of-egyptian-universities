# Project 23 - Data Contracts

## Status
Draft for team review.
Based on Project23 Team Plan V2.

## 1. General Standards

- Python version: 3.11.x
- Data format: CSV
- Encoding: UTF-8
- Column naming: snake_case
- Use relative paths.
- Missing values: empty CSV fields representing null.
- Unknown categories: Unknown.
- Nested values: JSON.
- Retrieval and logging timestamps: UTC.
- Never modify raw data.
- Intermediate outputs belong in data/interim.
- Rejected records belong in data/rejected.
- Only Member 6 publishes approved final datasets.
- Never commit API keys or credentials.
- Use feature branches and pull requests.

## 2. Shared Identifiers

- ror_id: Original ROR organization identifier.
- university_id: Unified university identifier using the ROR ID.
- source: Original data source.
- source_id: Record identifier within its original source.
- work_id: Unified research work identifier.
- doi: Normalized Digital Object Identifier.

The source and source_id combination identifies a source record.
Every work_id must be unique and reproducible.
Missing DOI values must never match each other.
The work_id generation method requires team approval.

## 3. File Ownership and Handoffs

Pending detailed contracts.

## 4. Data Schemas

Pending detailed schemas and team approval.

## 5. Handoff Rules

- Deliver files using the approved project paths.
- Follow the agreed column names and data types.
- Preserve source identifiers and raw references.
- Test outputs before handing them to another member.
- Report missing values and rejected records.
- Do not change shared schemas without team approval.
- Validate all final outputs before publishing.
