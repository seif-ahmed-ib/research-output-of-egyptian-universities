# Source Evaluation — Member 1 / Phase 1, Round 21

**Version:** 2026-11-30, Round 21 ROR handoff.
**Scope:** Assessment of sources for this project. Only ROR was ingested and profiled by Member 1; other-source assessments below are based on documentation and are not observed API-quality statistics.
**Related historical report:** `reports/source_evaluation_member1_round20_handoff.md`.

## Source reliability, readability, cleanliness, longevity and coverage

| Source | Reliability | Readability / format / access | Data cleanliness and coverage | Sustainability and project risks |
|---|---|---|---|---|
| ROR | Strong for curated research-organization identity and persistent IDs | Versioned Zenodo ZIP / JSON with nested names, types and relationships | 293 Egyptian organizations in the selected snapshot, including non-university entities; cannot substitute for an official accreditation register | Version changes, institution branches and parent/child attribution require explicit identity checks |
| OpenAlex | Useful scholarly works and affiliation metadata, not directly audited here | REST API / JSON, cursor/filter capabilities | Coverage and affiliation accuracy require separate empirical profiling by Member 2 | API limits and changing records; do not infer work counts from Member 1's ROR extract |
| Crossref | DOI-oriented publisher-deposited metadata, not directly audited here | REST API / JSON | DOI metadata, affiliations and missing fields vary; standalone coverage not assessed by Member 1 | Pagination, rate limits and DOI matching policy require Member 2 validation |
| Wikipedia | Supporting discovery reference, not formal university recognition | Public HTML listing and alternate spellings | Community-edited and potentially incomplete or stale | Confirm candidates against official institutional evidence; Member 3 owns extraction |
| Egyptian Supreme Council of Universities | Official evidence for local institutional categories | Public institutional web pages / HTML | A university listing confirms identity/recognition but does not by itself resolve every ROR identity or historical publication boundary | Institutional renames, campuses and historic inactive status need review |

## Sources and raw-snapshot provenance

- ROR v2.16, release 2026-11-19: `https://zenodo.org/records/24378467`.
- ROR dump information: `https://ror.readme.io/docs/data-dump`.
- OpenAlex API information: `https://help.openalex.org/api/`.
- Crossref REST API documentation: `https://www.crossref.org/documentation/retrieve-metadata/rest-api`.
- Wikipedia reference: `https://en.wikipedia.org/wiki/List_of_universities_in_Egypt`.
- Official SCU government universities list: `https://scu.eg/%D8%A7%D9%84%D8%AC%D8%A7%D9%85%D8%B9%D8%A7%D8%AA-%D8%A7%D9%84%D8%AD%D9%83%D9%88%D9%85%D9%8A%D8%A9/`.
- ROR raw archive: `data/raw/ror/v2.16-2026-11-19-ror-data.zip`.
- Shared raw manifest: `data/raw/MANIFEST.csv` (one ROR entry in the Phase 1 Member 1 snapshot).
- SHA256 is checked by the validation code; the recorded retrieval timestamp was a filesystem estimate, not an independently verified download time.

## Verified Round 21 ROR results

| Measure | Result |
|---|---:|
| Global ROR source records in the raw release | 152,297 |
| Egyptian organizations extracted from that release | 293 |
| Duplicate ROR identifiers among Egyptian organizations | 0 |
| Missing preferred Arabic name | 137 |
| Missing preferred English name | 33 |
| Missing both preferred-language fields | 26 |
| Accepted ROR university candidates | 72 |
| Excluded Egyptian ROR organizations | 219 |
| Institution-specific ROR reviews pending | 2 |
| Separately documented unmatched universities (outside ROR denominator) | 1 |

The 293 extracted organizations are exactly partitioned by 72 + 219 + 2.
The unmatched record does not acquire an invented or foreign ROR ID.
The reported preferred-language name gaps do not establish absence of all aliases.
The `former_names` field is not fully populated from an explicit recognized subtype.

## Scope decisions actually applied in Round 21

- **Academies:** Include eligible university-level recognized entities, not every independent institute.
- **International branches:** Distinguish an Egyptian institution from its foreign parent and its publications.
- **Zewail City:** Keep the ROR organization in `needs_review` until the university's attribution can be isolated from wider research activities.
- **Inactive/historical universities:** Include research from properly evidenced eligible historic periods; do not automatically exclude on current inactive status. El Asher still needs official historical date evidence and the team's research window.
- **Missing ROR:** Track Hurghada University separately as `unmatched` until a trustworthy identity match is available.

Three Round 20 pending cases were accepted in Round 21: Arab Open University (Egypt ROR), AASTMT, and the Arab Academy for Management, Banking and Financial Sciences. The remaining two reviews are Zewail City and El Asher University. See `reports/ror_scope_decisions_round21.csv` for the specific names, IDs, reasons and references.

## Quality and integration limitations

- `reports/data_quality_report_member1_verified_round21.md` includes observed ROR missingness, duplicate checks, nested array parsing and type distributions; two ROR-based figures are saved under `reports/figures/`.
- **Only ROR was ingested here.** No measured OpenAlex, Crossref or Wikipedia source quality is claimed by Member 1.
- Publication counts, cross-source merges, research attribution and before/after-cleaning comparisons require outputs from the responsible members. Do not label them verified before receiving and profiling their real datasets.
- The raw ZIP is preserved; new snapshots require provenance and manifest entries, never silent replacement.
- The project team should decide when/how to adopt this source evaluation into the team-owned `reports/source_evaluation.md` file. Member 1 must not overwrite another member's work.
- A dead source requires documented replacement and evidence of equivalence; an SCU list is a supporting institution register but not a like-for-like ROR-ID replacement. No unavailable source is asserted here.

## Current artifact references

- `data/interim/ror_egyptian_organizations.csv`
- `data/interim/ror_universities.csv`
- `reports/ror_university_review_round21.csv`
- `reports/ror_scope_decisions_round21.csv`
- `reports/ror_unmatched_universities_round21.csv`
- `reports/data_quality_report_member1_verified_round21.md`
- `docs/member1_round21_scope_handoff.md`
- `docs/member1_phase1_complete_worklog.md`

**Status:** Round 21 Member 1 handoff is reproduced; two entity-specific decisions and downstream team-owned data-quality comparisons remain open.
