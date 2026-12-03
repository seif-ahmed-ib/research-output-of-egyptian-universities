# Data Quality Report — Member 1 / Generated ROR baseline

> **HISTORICAL ROUND 20 REPORT:** The 69 accepted / 5 pending counts below reflect the earlier snapshot. Current report: `reports/data_quality_report_member1_verified_round21.md`.

**Generated (UTC):** 2026-11-30T17:40:29+00:00
**Status:** Verified ROR baseline and shared manifest. University scope remains provisional (5 pending cases); downstream cleaning is pending.

## Source

- ZIP: `data/raw/ror/v2.16-2026-11-19-ror-data.zip`
- SHA256: `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`
- Interim: `data/interim/ror_egyptian_organizations.csv`
- Rows / columns: **293 / 10**
- Duplicate rows: **0**
- Missing / duplicate ROR IDs: **0 / 0**
- All ten interim columns are strings; numeric/date ranges are not applicable to this table.

## Missing values

| Column | Missing count | Missing % |
| --- | --- | --- |
| ror_id | 0 | 0.00% |
| name_ar | 137 | 46.76% |
| name_en | 33 | 11.26% |
| aliases | 0 | 0.00% |
| acronyms | 0 | 0.00% |
| former_names | 293 | 100.00% |
| country_code | 0 | 0.00% |
| organization_type | 0 | 0.00% |
| relationships | 0 | 0.00% |
| raw_ref | 0 | 0.00% |

**Missing both preferred languages:** 26. Preserve source aliases and unlabelled names; do not invent Arabic or English translations. `former_names` is not currently separately populated, so nulls do not establish that institutions lack historical names.

## Nested JSON arrays

| Field | Empty [] | Nonempty | Invalid |
| --- | --- | --- | --- |
| aliases | 185 | 108 | 0 |
| acronyms | 125 | 168 | 0 |
| organization_type | 0 | 293 | 0 |
| relationships | 238 | 55 | 0 |

An empty `[]` array is **not** a null.

## Organization types (overlapping)

| Type | Organizations |
| --- | --- |
| education | 126 |
| funder | 57 |
| facility | 33 |
| government | 32 |
| nonprofit | 32 |
| company | 28 |
| healthcare | 22 |
| other | 14 |
| archive | 6 |

Types may overlap and **education is not synonymous with university**.

## Provisional university-review decisions

| Review status | Records |
| --- | --- |
| accepted | 69 |
| excluded | 219 |
| needs_review | 5 |

Input: `reports/ror_university_review_round20.csv`. Five policy cases are pending in the Round 20 review; no inclusion decision is inferred by this report. ROR-only excluded links are not treated as independently verified evidence.

## Figures

- [Member 1 figure](figures/member1_ror_missingness_before_cleaning.png) — generated on local machine; present
- [Member 1 figure](figures/member1_ror_organization_types_before_cleaning.png) — generated on local machine; present

## Data quality interpretation and limitations

- Source has 293 Egyptian ROR organizations; this is not a final work/publication dataset.
- The audit assesses parseability, identifiers, missingness, types and ROR mapping—not the legal status of each institution.
- No cleaned source from Members 2/3/4 was supplied, so **after-cleaning statistics are unavailable**.
- Hurghada University not matching this *local ROR snapshot* is a coverage issue to track, not a basis for inventing IDs.
- Preserve raw ZIP and collaborate on the team-owned `data/raw/MANIFEST.csv`; do not overwrite teammate contributions.

## Reproduction

Run from repository root: `python -m scripts.member1.snapshot_check`, `python -m scripts.member1.extraction_check`, `python -m scripts.member1.profile_check`, and `python -m scripts.member1.university_review_check`. Then rerun this generator to a **new** report filename.


## Verified Phase 1 handoff

| Check | Result |
|---|---|
| Egyptian ROR organizations | 293 |
| Accepted university candidates | 69 |
| Excluded organizations | 219 |
| Pending policy cases | 5 |
| Shared manifest checks passed | 11 |
| Manifest registered snapshots | 1 |

- University handoff: `data/interim/ror_universities.csv`.
- University inclusion decisions: `reports/ror_university_review_round20.csv`.
- Special-case evidence: `reports/ror_scope_evidence_proposals_round20.csv`.
- All university ROR IDs occur in the Egyptian organizations table.
- Pending university cases are excluded from the handoff.
- All tested raw references point to registered snapshots.
- The ROR manifest retrieval timestamp is an explicitly
  documented filesystem estimate, not a verified download time.
- The five special-case inclusion decisions need team approval.
- The research collection period is still unconfigured.
- After-cleaning metrics require outputs from the responsible members.

This report covers Member 1's Phase 1 work only.
It does not claim completion of publication extraction,
Wikipedia collection or final university matching.
