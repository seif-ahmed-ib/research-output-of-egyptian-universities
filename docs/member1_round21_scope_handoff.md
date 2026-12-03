# Member 1 ? Phase 1 / Round 21 Scope Handoff

## Dataset and review summary

- ROR snapshot: v2.16, dated 2026-11-19.
- Egyptian ROR organizations: **293**.
- Accepted university candidates: **72**.
- Excluded organizations: **219**.
- Entity-specific reviews pending: **2**.
- Separately documented unmatched institutions: **1**.
- Previous Round 20 accepted institutions: **69**.
- Round 21 added exactly three eligible ROR entities.
- All previously accepted rows were preserved.

The 72 + 219 + 2 categories partition the 293 ROR records.
The unmatched institution is outside that denominator.

## Adopted eligibility rules

| Rule | Treatment |
|---|---|
| SCOPE-01: Degree-granting academies | Include eligible, institutionally recognized university-level entities; exclude independent institutes outside the agreed university scope. |
| SCOPE-02: International branches | Include identifiable Egyptian university entities; prevent foreign-parent research from being attributed automatically to Egypt. |
| SCOPE-03: Zewail City | Identify the actual university entity; do not automatically assign all research-city or research-center output to it. |
| SCOPE-04: Inactive universities | Include research attributable to eligible historical periods; determine the relevant activity and collection dates before research attribution. |
| SCOPE-05: Missing ROR | Maintain a separate unmatched register; never invent or reuse an unrelated ROR ID. |

These are the adopted Member 1 scope instructions.
They do not establish that every institution has completed evidence review.

## Round 21 named-institution decisions

| Institution | ROR ID | Rule | Decision | Reason | Evidence URL recorded |
|---|---|---|---|---|---|
| Arab Open University | https://ror.org/037bdd431 | SCOPE-02 | accepted | Egyptian Arab Open University entity is listed by SCU; distinguish the Egyptian institution from its parent. | https://scu.eg/educational-institutions-with-international-and-framework-agreements/ |
| Arab Academy for Science, Technology, and Maritime Transport | https://ror.org/0004vyj87 | SCOPE-01 | accepted | AASTMT is listed by SCU as an eligible higher education institution. | https://scu.eg/educational-institutions-with-international-and-framework-agreements/ |
| Arab Academy for Management, Banking and Financial Sciences | https://ror.org/03dtnq041 | SCOPE-01 | accepted | The Arab Academy for Financial and Banking Sciences is listed by SCU; confirm ROR identity against institution naming. | https://scu.eg/educational-institutions-with-international-and-framework-agreements/ |
| Zewail City of Science and Technology | https://ror.org/04w5f4y88 | SCOPE-03 | needs_review | Zewail university is eligible, but the ROR record may represent the wider research city. University attribution must be isolated. | https://www.zewailcity.edu.eg/academics |
| El Asher University | https://ror.org/042967d53 | SCOPE-04 | needs_review | Secondary directory reports closure in 2013; confirm official historical dates and research collection period. | https://www.universitiesegypt.com/ar/about.aspx?EId=100 |

## Unmatched institution

| Name | Decision | Reason | Evidence URL recorded |
|---|---|---|---|
| Hurghada University | unmatched | Official Egyptian university; no confirmed match in the current extracted Egyptian ROR snapshot. | https://scu.eg/%D8%A7%D9%84%D8%AC%D8%A7%D9%85%D8%B9%D8%A7%D8%AA-%D8%A7%D9%84%D8%AD%D9%83%D9%88%D9%85%D9%8A%D8%A9/ |

Unmatched records are NOT inserted into the accepted ROR CSV.
The provided evidence URLs are review references, not an independent
live verification performed by this documentation generator.

## Outstanding entity-specific checks

1. **Zewail City:** verify ROR identity and separate university
   research attribution from the wider research-city activities.
2. **El Asher University:** verify official historical operation dates
   and the applicable research collection period. Its ROR status
   in the local snapshot is active, which is not conclusive historical evidence.

The institution-selection rules are not pending.
Only the specified evidence checks remain unresolved.

## Reproducibility and ownership

- Official accepted list: `data/interim/ror_universities.csv`.
- Review source: `reports/ror_university_review_round21.csv`.
- Decisions: `reports/ror_scope_decisions_round21.csv`.
- Unmatched: `reports/ror_unmatched_universities_round21.csv`.
- Verified report: `reports/data_quality_report_member1_verified_round21.md`.
- Round 20 files remain historical evidence and are not overwritten.
- Member 1 owns ROR extraction, review and profiling.
- Research attribution, Wikipedia ingestion and final cross-source matching
  remain with their respective team members.
- After-cleaning metrics require downstream outputs.
- Do not merge to main without team review.
