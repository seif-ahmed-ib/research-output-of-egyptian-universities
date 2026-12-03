# Source Evaluation - Project 23 Phase 1

> **HISTORICAL ROUND 20 EVALUATION:** This file retains earlier counts and pending decisions. See the updated `reports/source_evaluation_member1_round21_handoff.md` for current figures.

**Status:** Local draft; pending team review.

**Evaluation date:** 2026-11-29.

## 1. Purpose and Scope

The project studies research output associated with Egyptian
universities. It combines organization identity data,
publication metadata, and reference lists of universities.

This report evaluates reliability, access methods, formats,
expected data quality, coverage gaps, and integration risks.

Only ROR has been ingested and profiled by Member 1 so far.
Statements about other sources are documentation-based
assessments, not measured extraction results.

## 2. Source Comparison

| Source | Role | Access / format | Reliability | Main limitation |
|---|---|---|---|---|
| ROR | Research organization identities | Zenodo data dump, ZIP containing JSON and CSV | High for persistent identifiers and curated registry metadata | Not an exhaustive official Egyptian university register |
| OpenAlex | Works, authors, institutions and affiliations | REST API, JSON | Useful structured scholarly metadata | Institutional attribution and coverage require validation |
| Crossref | DOI and publisher-deposited publication metadata | REST API, JSON | Strong DOI-oriented metadata source | Deposited metadata varies in completeness |
| Wikipedia | Discovery and cross-checking of university names | Public web page / HTML | Useful as a secondary reference | Community-edited; not accreditation authority |
| Egyptian SCU | Verification of university identity and status | Official website / HTML | Authoritative institutional reference | Categories and institutional changes need interpretation |

## 3. ROR - Primary Organization Source

**Provider:** Research Organization Registry.

**Release used:** v2.16, dated 2026-11-19.

**Snapshot:** `data/raw/ror/v2.16-2026-11-19-ror-data.zip`

**Release record:** https://zenodo.org/records/24378467

**Documentation:** https://ror.readme.io/docs/data-dump

### Strengths

- Persistent ROR identifiers for research organizations.
- Names, name variants, organization types, locations,
  and institutional relationships.
- Versioned downloadable snapshots supporting reproducibility.
- JSON retains nested structure better than flattened CSV.

### Observed Phase 1 results

- Egyptian organizations extracted: **293**.
- Unique ROR IDs: **293**.
- Duplicate ROR IDs: **0**.
- Missing preferred Arabic names: **137**.
- Missing preferred English names: **33**.
- Missing both preferred-language fields: **26**.
- Accepted university candidates: **69**.
- Excluded organizations: **219**.
- Organizations awaiting review: **5**.

These are results from the current local extraction and
manual review, not universal ROR quality statistics.

### Limitations

- ROR includes many types of organizations, not universities only.
- University names and legal identities can change over time.
- Some Egyptian university records may be absent from the
  selected release or not discoverable by the current matching.
- Some entities may represent a university system, campus,
  parent institution, hospital, or affiliated research unit.
- Preferred-language name gaps do not necessarily imply
  that the original ROR record contains no name.
- The current `former_names` column is unmapped/null because
  an explicit former-name category was not identified.
- Branches, academies, and institutional complexes need
  an agreed inclusion policy.

### Reproducibility

The original raw ZIP is preserved locally.
Member 1 extraction and validation code is in `src/files.py`.

The raw snapshot must not be silently replaced.
The shared `data/raw/MANIFEST.csv` now contains one verified ROR snapshot entry.
Further entries require coordination with the responsible team members.

## 4. OpenAlex - Publication and Affiliation Source

**Documentation:** https://help.openalex.org/api/

**Authentication and usage limits:**
https://help.openalex.org/api/authentication/

**Access:** REST API returning JSON.

**Relevant entities:** Works, institutions, authors,
publication sources, and research topics.

### Strengths

- Structured records for scholarly works and institutions.
- Supports filters, pagination, and selected fields.
- Can help connect institution identifiers to publications.

### Limitations and risks

- Affiliation matching is not guaranteed to be complete.
- Publication counts depend on filtering and attribution rules.
- API usage is subject to budgets and request limits.
- Data may change after the ROR snapshot date.

**Project status:** Documentation reviewed.
No Phase 1 OpenAlex publication extraction has been
measured or verified here.

## 5. Crossref - DOI Metadata Source

**Documentation:**
https://www.crossref.org/documentation/retrieve-metadata/rest-api

**Access:** REST API returning JSON metadata.

### Strengths

- DOI-based identification of scholarly outputs.
- Bibliographic details deposited by members and sources.
- Potential cross-checking of publication metadata.

### Limitations and risks

- Missing fields and affiliations may affect matching.
- Crossref is not a complete list of all scholarly outputs.
- Publication records must be joined using verified identifiers.
- API rate limits and pagination need consideration.

**Project status:** Documentation reviewed.
No Crossref API quality metrics have been measured here.

## 6. Wikipedia - University Discovery Reference

**Page:**
https://en.wikipedia.org/wiki/List_of_universities_in_Egypt

**Access:** Public HTML list.

### Strengths

- Helps discover alternative institution names.
- Useful for identifying potential omissions.
- Can provide leads for additional official verification.

### Limitations and risks

- Publicly editable, so entries can be incomplete or outdated.
- Categories do not establish legal recognition.
- Different spellings can produce false mismatches.

**Policy:** Treat Wikipedia as supporting evidence only.
University status should be checked against official sources.

## 7. Official Egyptian University References

**Supreme Council of Universities:** https://scu.eg/

Official university lists are preferred for checking
institutional recognition and classification.

However, inclusion in a broader higher-education list
does not automatically make an organization an independent
university for this project's dataset.

Special cases include international branches,
academies, technological institutions, and organizations
hosting foreign university campuses.

## 8. Data Integration Considerations

- Use ROR ID for organization identity where available.
- Keep original ROR names and names with language/type metadata.
- Do not invent missing Arabic or English names.
- Use verified identifiers rather than name-only joins
  whenever possible.
- Avoid counting a parent and branch as separate universities
  without an agreed definition.
- Preserve provenance, original identifiers, and snapshots.
- Review possible duplicate publications across providers
  before building research-output metrics.
- Coordinate shared schema and manifest changes with the team.

## 9. Current Open Issues

- Final university inclusion criteria need agreement.
- 211 Egyptian ROR organizations still need review.
- Some official universities may have no match in the
  selected local ROR release.
- The university export is not yet final.
- Source API collection and integration results remain pending.
- Before/after cleaning quality comparison requires
  Member 4's cleaned output.

## 10. Overall Assessment

ROR is suitable as the primary institutional identity
backbone but should not be interpreted as an exhaustive
list of accredited Egyptian universities.

OpenAlex and Crossref are complementary publication
metadata sources, subject to further validation.

Wikipedia assists discovery, while official Egyptian
university references support institutional verification.

**This report is a Phase 1 draft, not a claim that all
sources have already been collected or integrated.**


## 10. Member 1 ? Round 20 source evaluation update

This update supersedes the earlier university-review
counts shown in previous report drafts.

| Metric | Verified result |
|---|---:|
| ROR global source records | 152,297 |
| Egyptian organizations | 293 |
| Accepted university candidates | 69 |
| Excluded organizations | 219 |
| Pending policy decisions | 5 |
| Universities in provisional handoff | 69 |
| Manifest entries | 1 |
| Shared manifest validation checks passed | 11 |

### University eligibility and coverage

Eligibility follows the proposed rules in
`Project23_Phase1_University_Scope_Rules.md`:

- Academic degree programs alone do not establish eligibility.
- Egyptian branches must have distinguishable identities.
- Zewail City requires correct university-level attribution.
- Inactive and withdrawn records require historical review.
- Institutions without a reliable ROR match remain unmatched,
  without fabricated identifiers.

The five unresolved cases and supporting evidence are
documented in
`reports/ror_scope_evidence_proposals_round20.csv`.

The study period is not yet set in `config.yaml`.
Decisions depending on the historical study period
must remain conditional.

### Source integrity and limitations

The ROR snapshot is registered in `data/raw/MANIFEST.csv`.
Its SHA256 was verified by the shared validator.

The manifest's retrieval timestamp is estimated from
local filesystem metadata, not independently established
from the original HTTP response.

The current university handoff is
`data/interim/ror_universities.csv`.
It contains only the 69 accepted ROR candidates.

Official institutional evidence and team approval remain
necessary for unresolved cases. ROR activity status alone
is not sufficient evidence of institutional eligibility.

API publication collection, Wikipedia extraction,
university matching and downstream cleaning belong to
their respective project members.
