# Project 23 final compliance audit

**Technical readiness: verified. Academic evidence: incomplete. Administrative readiness: incomplete.** The adopted release is reproducible with the exact pinned workspace environment. The overall submission is **NOT READY for unconditional handoff** because the instructor-assigned parameter, acceptance of historical imports, authentic contribution evidence and the completed cover sheet still require external evidence or human action. These findings do not predict marks.

The preserved 109-item matrix now records **99 VERIFIED PASS, 1 PARTIAL, 8 NOT VERIFIED, 1 NOT APPLICABLE and 0 FAIL**.

| Cover-sheet category | Current evidence |
|---|---|
| Ingestion & Provenance | All 787 payload hashes and the physical manifest inventory match. Historical ROR/Wikipedia acquisition remains partial. A controlled no-network demonstration passed. The conditional credentialed live sample remains unverified. |
| Profiling & Cleaning | Verified. The coordinator personally approved all five fuzzy decisions. The replay has 67 accepted, 43 unmatched, 1 rejected and no pending review. All 11 balances are zero. |
| Dates, Transformation & Text | Verified for the implemented operations. Every scoped organization has an official Arabic label supported by ROR or the six sourced additions. Dates retain precision, and the published foreign source-code label describes the actual domain. |
| Integration & Validation | Verified. Analytical joins and eight auxiliary keyed operations have measured endpoint counts. The independent pass resolved all lineage and all 23 checks passed. |
| Visualization & Publishing | The six mandatory pipeline figures, seventh supplementary figure, README and exact-environment replay are verified. The instructor-assigned twist, team number and authentic six-member history are still open. |

## Approved matching

Seif Ahmed Ibrahim explicitly confirmed in this conversation that he personally reviewed and approved all five decisions on 2026-12-11 Cairo time. The exact reviewed entries, URLs and rationales are recorded in manual_matches.csv. Thresholds were unchanged.

| Wikipedia name | Previous automated result | Approved decision | Evidence |
|---|---|---|---|
| Banha University | Fuzzy accepted at 93.8, margin 20.6 | Approve `03tn5ee41` | Local ROR contains `Benha University`, `Université de Banha`, `جامعة بنها` and `bu.edu.eg`. The official profile and contact page use both transliterations. Benha National has its own ID `01eem7e49`. The 1976 branch and 2005 independent-university dates describe different events. [Official university profile](https://bu.edu.eg/en/univ_info/bu_profile.php) · [Official Banha contact wording](https://bu.edu.eg/en/univ_info/contact.php). |
| Deraya University in Minya | Fuzzy needs review at 79.1, margin 7.7 | Approve `05252fg05` | Local ROR records Deraya University and `جامعة دراية` with `deraya.edu.eg`. The government list names Deraya in Minya and OpenAlex corroborates the same domain and ROR ID. [Egyptian government university list](https://sis.gov.eg/en/egyptians-abroad-portal/education/university-education/updated-list-of-accredited-higher-education-institutions/) · [OpenAlex institution](https://openalex.org/institutions/I4401727001). |
| City University of Cairo | Fuzzy candidate Cairo University `03q21mh05` at 80.0 | Approved unmatched in this snapshot | CUC identifies as a private university established under decree 53/2020. Cairo University has a separate identity and ROR homepage `cu.edu.eg`. The snapshot yielded no matching CUC name or `cuc.edu.eg` domain. [City University profile](https://cuc.edu.eg/Engineering/page-FacultyOverview) · [Government university list](https://sis.gov.eg/en/egyptians-abroad-portal/education/university-education/updated-list-of-accredited-higher-education-institutions/). |
| May University in Cairo | Fuzzy candidate Cairo University `03q21mh05` at 82.1 | Approved unmatched in this snapshot | MUC is a separate private university in 15 May City, decree 560/2019. No matching MUC name or `muc.edu.eg` domain was found in the snapshot. [May University profile](https://www.muc.edu.eg/about). |
| Nile Valley University | Fuzzy candidate Nile University `03cg7cp61` at 81.1 | Approved unmatched in this snapshot | The Egyptian university uses `nv.edu.eg`, decree 437/2021. The candidate is Nile University at `nu.edu.eg`, decree 255/2006. The similarly named ROR `028gajb68` is in Sudan and uses `nilevalley.edu.sd`. [Egyptian Nile Valley University](https://nv.edu.eg/About) · [Nile University history](https://www.nu.edu.eg/nu-glance/history) · [Egyptian government university list](https://sis.gov.eg/en/egyptians-abroad-portal/education/university-education/updated-list-of-accredited-higher-education-institutions/). |

All seven accepted acronym and alias rows were also compared with their local ROR registrants. This was an evidence review of identities, independent of the date values.

| Accepted Wikipedia label | Method and score | Local evidence and proposed action |
|---|---|---|
| Benha Naitional University | acronym, 100 | `01eem7e49`, BNU, Benha National University, `جامعة بنها الأهلية`, `bnu.edu.eg`. Keep. |
| Alamein International University | acronym, 97.0 | `0019h0z47`, AIU, AlAlamein International University, `جامعة العلمين`, `aiu.edu.eg`. Keep. |
| Al Salam University in Egypt | acronym, 80.0 | `012crs830`, SUE, Al Salam University, `جامعة السلام بمصر`, `sue.edu.eg`. Name and institution corroborate the abbreviation. Keep. |
| El Sewedy University of Technology | acronym, 97.0 | `05kay3028`, SUT, ElSewedy University of Technology, `sut.edu.eg`. Keep. |
| Modern Sciences and Arts University | acronym, 86.4 | `01nvnhx40`, MSA, October University of Modern Sciences and Arts, `msa.edu.eg`. Keep. |
| Horus University | alias, 100 | `05qh69251`, HUE, matches `Horus University` and `Horus University – Egypt`, `horus.edu.eg`. Keep. [Horus University profile](https://horus.edu.eg/about-hue/hue-at-a-glance/). |
| Newgiza University | alias, 100 | `05p2jc137`, has both `Newgiza University` and `New Giza University`, `ngu.edu.eg`. Keep. |

The government list independently identifies the relevant Egyptian universities and separates Banha University from Banha National. [Government university list](https://sis.gov.eg/en/egyptians-abroad-portal/education/university-education/updated-list-of-accredited-higher-education-institutions/).

## Measured release deltas

- **65,074 publications, 72 scoped ROR organizations, 89,382 work–university links and 11 final tables**. Seven of the 11 CSVs matched the prior release byte-for-byte. Works, work–university links, work–country links and work topics are unchanged.
- The remaining tables changed for approved and documented reasons. The universities table adds six Arabic labels and changes Deraya University from Unknown to Private with a founding year of 2010. The dictionary explains sourced names and the two-letter source-code domain. Lineage gains one Wikipedia pointer and records the six added Arabic labels as enrichments via the linked raw ROR record and change IDs. Its total is **70,457**.
- Deraya is linked to **188 distinct works**. Group counting de-duplicates within groups, so the changes are **Private +138 to 7,860** and **Unknown −187 to 839**. Public stays 61,527 and National stays 2,003. Group attribution changed while corpus membership stayed the same.
- The six Arabic names are in [the enrichment register](../university_arabic_names.csv), keyed by ROR ID with a source and retrieval date per entry. The original registry is preserved. The inherited 72-record scope includes Assiut University Hospitals because the snapshot classifies it as active education and its English name matches the existing rule. The enrichment identifies it as the hospital system, separately from Assiut University.
- The validator checks two-letter source-code shape, uniqueness, foreign-key membership and the exclusion of EG. All nine XK links were preserved. The dictionary and validation description distinguish supported source codes from ISO membership. [Eurostat country-code glossary](https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Glossary%3ACountry_codes).

## Integration and acquisition

The integration report records the DOI, source contributor, university affiliation and name-enrichment joins, plus both statistics joins. The auxiliary CSV adds measured left and right inputs, key, type, expected cardinality, actual maximum right multiplicity, outputs, matched and unmatched endpoints, duplicate prevention and missing-key handling for country enrichment, official Arabic names, contributor lookup, abstracts, topics, term aggregation, source IDs and lineage changes. The independent check verified all eight count identities.

The [acquisition evidence](SOURCE_ACQUISITION_EVIDENCE.md) distinguishes original archive bytes, historical Git evidence, current implementation and the controlled demonstration. The exact ROR and Wikipedia blobs are present in authentic local history. The estimated ROR timestamp is preserved. No contemporaneous request logs, robots response or historical pacing evidence were found. Live credentialed collection was not authorized.

Page 2 requires a personal twist. Page 26 and the cover sheet do not record the team’s assigned date window. Both API run records cover 2025, which remains the working scope. Figure 01 describes one year of institutional comparisons. Figure 05’s citation distributions were independently confirmed identical.

## Verification, roster and publication

The local environment uses Python 3.11.9. All nine pinned dependencies matched and pip check reported no broken requirements. A fresh isolated raw-only copy completed the full replay with outbound socket calls and subprocess startup blocked. **63 tests passed.** Validation passed all 23 checks and the independent verifier found zero failures. The three seeded records and merged record W-c0938466442b6d49 resolved to their raw files and change events. See [the verification log](../logs/final_verification.log).

[The marked cover sheet](PROJECT_23_COVER_SHEET.pdf) selects Project 23. Its roster, handwritten attendance and examiner fields are blank. The supplied materials do not establish the team number or the six verified student IDs and names. The sibling Git checkout, branch refs and historical blobs were inspected without modifications. Attribution of all six members is still unverified, including the member5 local ref that contains only the common scaffold. Use [the exact Windows CMD handoff](GITHUB_PREPARATION_CMD.md) to preserve genuine history and exclude credentials and stale outputs. No push was performed.

Use the [submission checklist](FINAL_SUBMISSION_CHECKLIST.md), [requirements matrix](REQUIREMENTS_TRACEABILITY_MATRIX.csv) and [authoritative Arabic defense guide](TEAM_MEMBER_DEFENSE_GUIDE_AR.md).
