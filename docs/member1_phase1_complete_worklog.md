# Project 23 — Member 1 / Phase 1: Complete Work History, Decisions & Troubleshooting

> **CURRENT HANDOFF — V5 (2026-12-01):** The ROR baseline remains 293 Egyptian organizations, 72 provisional university candidates, 219 excluded and 2 entity-specific reviews. Member 1 V5 fixes passed 251 combined tests after merging Member 6 `main`. Sections 0–9 reflect the earlier Round 20 checkpoint; the Round 21 follow-up and V5 stages below are chronological history. See `docs/member1_current_handoff_index.md`.

> **Project:** Research Output of Egyptian Universities
> **Owner / scope:** Member 1 — Files, ROR source ingestion, source profiling, university eligibility review and source documentation
> **Working branch:** `feature/member1-files`
> **Activity covered:** 29 November – 1 December 2026 (historical Round 20 checkpoint + Round 21 + V5)
> **Status at the earlier Round 20 checkpoint:** **Technical checks passed; five special cases and Git publication remained open then.** See V5 stages below for current status.
> **Evidence basis:** `Windows PowerShell 5(1).docx` (uploaded local PowerShell session, approximately 1,891 parsed pages), the corresponding command outputs, and the follow-up Phase 1 commands and outputs reported in the conversation. This is an **organized, evidence-based work history**, not a verbatim reproduction of the enormous terminal transcript.

## 0. Read this first: what this document does — and does not — prove

The purpose of this document is to answer **what we changed, why we changed it, which errors occurred, how they were resolved, which commands verified the fix, and what remains unfinished**. It is written so a teammate, teaching assistant, or examiner can follow the full development path without reading thousands of pages of PowerShell output.

- **Verified locally:** The ROR snapshot's checksum; extracting **293** Egyptian organizations from **152,297** global ROR records; reproducing the **293 × 10** interim CSV; the **69-row** provisional university handoff; shared-manifest validation (**11 passed checks**); notebook execution (**13/13 code cells, zero execution errors**) after repairing its syntax; the verified report generator; and the last reported project-wide test run (**160 passed**).
- **Not independently finished:** Institutional approval of **five special cases**; final historical collection period; exhaustive independent evidence for **all** excluded institutions; downstream “after cleaning” metrics; Git commit/push/PR. The **69 accepted** are *current reviewed candidates*, not a claim that the complete authoritative list of Egyptian universities is settled.
- **No claim about other members:** We did **not** implement Member 2's scholarly API collection, Member 3's Wikipedia extraction, Member 4's final university matching/cleaning, or Member 6's pipeline implementation. We **used** their shared data contracts/validation interfaces for compatibility checks only.
- **Safety principle:** Raw snapshots are immutable. Create new files with exclusive/no-overwrite behavior. Preserve previous draft rounds, and never stage broad directory trees without reviewing their contents. This history must not be mistaken for proof of remote Git publication.

### ملخص سريع بالعربي — شرح اللي حصل فعليًا

بدأنا باستنساخ الريبو والانتقال لفرع **Member 1**، وبعدها ضمّينا تحديثات `main` بعملية Fast-forward من غير ما نغيّر شغل زمايلنا. ظبطنا بيئة **Python 3.11.9**، ثم حمّلنا نسخة **ROR v2.16** الموثقة بالـChecksum، وفحصنا ملفات الـJSON والـCSV داخل الـZIP. من **152,297** سجل عالمي طلعنا **293 مؤسسة في مصر** ووحّدناها في جدول من **10 أعمدة** مع `raw_ref` يرجع لكل سجل أصلي.

عند اختيار الجامعات اكتشفنا إن مجرد وجود كلمة **University** أو النوع `education` مش معناه إن المؤسسة جامعة فعلًا؛ فيه مستشفيات جامعية، شبكات جامعات، معاهد وأكاديميات. علشان كده عملنا **20 جولة مراجعة محفوظة**، وانتهينا إلى **69 مقبولة** و**219 مستبعدة** و**5 محتاجة قرار من الفريق**. لم نفترض إن أي حالة من الخمسة اتقبلت لمجرد إن ROR كاتب `active`، ولم نخترع ROR ID لأي جامعة مش متطابقة.

اشتغلنا على `src/files.py` و`src/profiling.py` والاختبارات والرسومات، وأضفنا **Manifest** فيه الـSHA256 ومعلومات المصدر، واختبرناه باستخدام كود التحقق المشترك فنجح في **11 اختبارًا**. قدرنا كمان نعيد بناء **293** مؤسسة و**69** جامعة من المصدر الخام، بدل الاعتماد على CSV محفوظ فقط. أثناء الشغل حلّينا مشاكل في Regex، وأسماء الأعمدة، ومكتبات Jupyter، وسطر Python مكسور في الـNotebook، ونص قديم في مولّد التقرير. وبعد التصحيح اشتغلت **13 خلية كود** كاملة بدون أخطاء، وآخر تشغيل اختبارات سجّل **160 passed**.

**اللي لسه ما خلصش:** موافقة الفريق على المؤسسات الخمسة، تحديد فترة جمع الأبحاث، مراجعة كفاية الأدلة لبعض الاستبعادات، تصحيح رابط الـNotebook القديم في ملفين من التوثيق، ومراجعة الـGit staging ثم الـCommit والـPull Request. نجاح الاختبارات الفنية لا يساوي اعتماد كل قرارات البحث، ولا معناه إن شغل Members 2/3/4 اتعمل.

### Key terms

| Term | Meaning in this project |
|---|---|
| **ROR** | Research Organization Registry, used for stable research-organization identifiers and metadata. |
| **Raw snapshot** | Original immutable source download; we used ROR v2.16's ZIP. |
| **Interim** | Parsed/structured intermediate datasets, not the final integrated research-output dataset. |
| **Manifest** | Registration of raw file path, provenance, retrieval metadata, hash and row count. |
| **`raw_ref`** | A JSON object connecting an interim row back to its source file, locator and source ID. |
| **Accepted / Excluded / Needs review** | Review decisions on **293 ROR organizations**; not publication-level classifications. |
| **Handoff** | Member 1's university shortlist for other members, pending agreement on scope. |
| **Provisional** | Technically valid output whose inclusion-policy decisions have not all been approved. |

---

## 1. Chronological implementation history — from first command to last audit

### Stage 01 — Getting the repository and protecting teammates' work

**Initial situation.** The project repository did not yet exist locally. We cloned the team's repository, inspected available remote branches, and switched to `feature/member1-files`, rather than editing `main` or another member's feature branch.

**Issue encountered.** The Windows `cmd.exe` syntax `cd /d "..."` was pasted into **PowerShell**. PowerShell's `Set-Location` does not accept `cmd`'s `/d` switch and returned `A positional parameter cannot be found...`.

**Resolution.** Use PowerShell `Set-Location -LiteralPath "..."` or `cd "..."`, quoting paths with spaces. The clone and feature-branch switch then succeeded.

**Important sync decision.** The local Member 1 branch was behind `origin/main`. We inspected the differences and fast-forwarded it with `git merge --ff-only origin/main`. This incorporated the shared scaffolding, `docs/data_contracts.md`, `src/pipeline.py`, `src/validation.py`, tests, shared logging and `.gitignore` without changing team code manually.

**Proof/commands.** `git branch -a`, `git status`, `git log HEAD..origin/main`, `git diff --stat HEAD origin/main`, `git merge --ff-only origin/main`, `git branch --show-current`. Successful local fast-forward ended at `f5ad88f` at that point in the transcript. **No commit by Member 1 was made during this sync.**

### Stage 02 — Matching the required Python environment

**Situation.** `python --version` initially returned **3.12.6**, while `config.yaml` specified **Python 3.11**.

**Resolution.** Checked installed interpreters with `py -0p`, selected **Python 3.11.9**, and created `.venv` with `py -3.11 -m venv .venv`. Installed `requirements.txt`, checked dependencies with `pip check`, and ran baseline tests.

**Result.** Baseline was **119 passed**. This established that Member 1 changes could be evaluated against a known, working team environment.

**Important note.** Later notebook execution also required **`ipython`, `ipykernel`, `nbclient`, `nbformat`**, which were installed into `.venv` when that need was discovered; do not assume they were already part of the original team's requirements.

### Stage 03 — Discovering the exact ROR release

**Action.** Queried the Zenodo record metadata for ROR version **v2.16** (release dated **2026-11-19**), record **24378467**. Identified the archive `v2.16-2026-11-19-ror-data.zip` and the published **MD5** checksum.

**Important evidence.** The ZIP download was approximately **38.97 MiB** / **40,861,154 bytes**. It contains `v2.16-2026-11-19-ror-data.json` and `v2.16-2026-11-19-ror-data.csv`.

**Reasoning.** Use a **versioned, immutable snapshot** rather than a moving API response so results remain reproducible.

### Stage 04 — Downloading, checking integrity and inspecting archive structure

**Action.** Downloaded the ZIP into `data/raw/ror/`, checked publisher MD5 against metadata, calculated a local SHA256, and inspected ZIP member names and sample JSON/CSV columns. Subsequent helpers were designed to avoid replacing already valid raw snapshots.

**Observed SHA256:**

```text
40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
```

**What was learned.** The original JSON has nested `locations`, `names`, `types`, `relationships`, `status`, etc. The source CSV has **flattened** fields (such as `locations.geonames_details.country_code` and `names.types.ror_display`), not exactly the project's ten-column interim schema. JSON is preferable for preserving nested source evidence.

**Integrity practice.** Validate checksums before trusting data and reject accidental overwrites. Raw files are preserved unchanged.

### Stage 05 — First Egyptian-organization discovery and candidate exploration

**Action.** Read the ZIP's source CSV in chunks for initial exploration, selected organizations with an Egyptian location (`EG`), and inspected naming/type combinations.

**Results:** **293** Egyptian organization records; **293** unique ROR IDs; **0** duplicated IDs. Early exploration identified **81** university-name matches, **126** organizations with ROR `education` type, **74** satisfying both tests, and **52** `education` records without a university-like name.

**Critical discovery.** A name containing *University* could refer to a **university hospital** or **university network**. Conversely, a genuine qualifying institution may not contain that word in English. Thus **neither a text match nor ROR's `education` type can serve as the sole eligibility rule**.

### Stage 06 — Fixing the first regular-expression error

**Error.** `re.error: nothing to repeat at position 24` (and a later variant at position 34) occurred while building university-name search patterns that included Arabic/mixed pasted text.

**Resolution.** Correct the pattern construction; represent the Arabic word `جامعة` safely using `\u062c\u0627\u0645\u0639\u0629`, then validate the regex before using `Series.str.contains`. Later screening treated keyword matches as **discovery aids**, not automatic acceptance.

**Takeaway.** Unicode/console paste formatting can corrupt a regular expression. Use testable patterns, and distinguish candidate discovery from domain classification.

### Stage 07 — Building safe file helpers in `src/files.py`

**Action.** Implemented and tested file-integrity and ROR-ingestion helpers in the Member 1 module:

- `sha256_file` and `verify_sha256` for file hashes.
- `build_manifest_record` for a manifest-compatible provenance row.
- `iter_egyptian_ror_records` to select Egyptian source records from the ZIP JSON while retaining original record positions.
- `ror_record_to_row` to map real ROR source data to the ten-column interim contract.
- `download_snapshot` to reuse valid files or write a new verified snapshot without replacing existing ones.
- `export_egyptian_ror_csv` to export a project-contract CSV without silently overwriting any previous output.

**Problem: `src/files.py` already exists.** A `PowerShell Out-File ... -NoClobber` correctly refused to overwrite an existing file. We then inspected the existing module and proceeded with **non-destructive, targeted additions**, not blind replacement.

**Problem: missing import.** A test run raised `ImportError: cannot import name 'ror_record_to_row' from 'src.files'` because the conversion helper had not yet been added to the available module. Adding the needed function and rerunning its tests resolved the mismatch.

**Takeaway.** An intentional `NoClobber` refusal is **protection**, not permission to force overwrite. Keep source helpers reusable by other members without changing their modules.

### Stage 08 — Extracting the ten-column Egyptian ROR CSV

**Action.** Converted real ROR JSON records into `data/interim/ror_egyptian_organizations.csv`, preserving nested arrays as JSON text and `raw_ref` as an explicit source-provenance object.

**Contract:**

```text
ror_id, name_ar, name_en, aliases, acronyms, former_names,
country_code, organization_type, relationships, raw_ref
```

**Result:** **293 rows × 10 columns**; all `country_code == "EG"`; unique, nonempty `ror_id`; parsable JSON fields; all examined `raw_ref` source indices aligned with actual source rows.

**What was deliberately not done.** We did not fill absent Arabic/English labels by guessing translations, remove non-university organizations from the full Egyptian extraction, or infer that every education institution is a university.

### Stage 09 — Interpreting missing names and source semantics

**Measured facts:** `name_ar` missing **137** (46.76%); `name_en` missing **33** (11.26%); **26** records missing both preferred-language columns; `former_names` missing **293** in the current mapping.

**Why it matters.** A null preferred-language field **does not prove that the source record has no name**. The actual ROR JSON can contain display labels, other languages, acronyms and aliases. The fully null `former_names` field is a **mapping limitation**, not evidence that no institution has ever had another name.

**Decision.** Preserve the original source data, report the gap, and avoid inventing names.

### Stage 10 — Nested JSON, source validity and type profiling

**Measured array quality:**

| Nested column | Empty arrays | Nonempty arrays | Invalid arrays |
|---|---:|---:|---:|
| `aliases` | 185 | 108 | 0 |
| `acronyms` | 125 | 168 | 0 |
| `organization_type` | 0 | 293 | 0 |
| `relationships` | 238 | 55 | 0 |

**ROR type membership (categories overlap):** `education=126`, `funder=57`, `facility=33`, `government=32`, `nonprofit=32`, `company=28`, `healthcare=22`, `other=14`, `archive=6`. Type counts **must not** be summed as if each organization had one exclusive type.

**Other checks:** duplicate rows **0**; invalid ROR ID **format** **0**; invalid `raw_ref` **0**; mismatch between `raw_ref.source_id` and row `ror_id` **0**. The format check does **not** establish ROR checksum validity or live-registry existence.

### Stage 11 — University review: 20 preserved rounds, not one opaque filter

We created `reports/ror_university_review_draft.csv` and successive files `reports/ror_university_review_round1.csv` through `round20.csv`. Each round built on earlier decisions rather than silently replacing history. Accepted/rejected status changed only with a documented review rationale; genuinely ambiguous records stayed `needs_review`.

#### Complete round-by-round counts recorded in PowerShell

| Round | Accepted | Excluded | Needs review | Main progress |
|---:|---:|---:|---:|---|
| 1 | 0 | 2 | 291 | Began explicit exclusions. |
| 2 | 0 | 9 | 284 | Separated university hospitals and related entities. |
| 3 | 8 | 9 | 276 | First positively reviewed universities. |
| 4 | 16 | 9 | 268 | Added accepted universities with evidence. |
| 5 | 27 | 9 | 257 | Expanded accepted university coverage. |
| 6 | 35 | 9 | 249 | Continued verified candidates; searched for Hurghada University. |
| 7 | 43 | 9 | 241 | Additional positively reviewed universities. |
| 8 | 52 | 9 | 232 | Expanded accepted list. |
| 9 | 64 | 9 | 220 | Reviewed remaining name-based candidates. |
| 10 | 69 | 9 | 215 | Established current set of **69** accepted. |
| 11 | 69 | 13 | 211 | Further exclusion decisions; first quality/source drafts reflect this interim state. |
| 12 | 69 | 28 | 196 | Reviewed non-university organizations missed by earlier filters. |
| 13 | 69 | 48 | 176 | Screened independent institutes and non-university educational bodies. |
| 14 | 69 | 58 | 166 | Additional evidence-backed exclusions. |
| 15 | 69 | 63 | 161 | Continued screening ambiguous education records. |
| 16 | 69 | 71 | 153 | Excluded more institutions outside agreed candidate scope. |
| 17 | 69 | 74 | 150 | Exported a **69-row draft**; left five named policy cases undecided. |
| 18 | 69 | 99 | 125 | Screened 25 additional non-university organizations. |
| 19 | 69 | 113 | 111 | Continued detailed screening, including named academy/organization cases. |
| 20 | **69** | **219** | **5** | Current comprehensive review outcome, **293 total**. |

**Important:** A changed count demonstrates **review progress**, not independent legal/accreditation verification of every judgment. Round 20 is the current review **source of truth**; older Round 11 figures are obsolete for the final reports.

### Stage 12 — False positives, institutional categories and missing matches

**Repeated challenge.** Organizations such as university hospitals, networks, research facilities, institutes, academies and foundations may have university-like names or an `education` ROR type. These must be checked against **institutional identity**, not merely a substring or type label.

**Special search:** Hurghada University was not reliably matched in the **local Egyptian ROR v2.16 extraction**. This is recorded as a **coverage / unmatched risk**, *not* proof that the university does not exist, nor justification to invent an ROR ID.

**Another error.** An analysis script produced `KeyError: 'name_ar'` when applying an interim-schema column name to data still shaped like original/flattened ROR data. Fix: inspect actual column names, then use the appropriate real schema or convert source records before querying them. Re-running the corrected review resolved the immediate inspection problem.

### Stage 13 — Five explicit policy cases, not silent acceptance

The following cases remained `needs_review` at Round 20:

| ROR ID | Institution | Main issue |
|---|---|---|
| `https://ror.org/037bdd431` | Arab Open University (Egypt) | Egyptian branch identity and attribution to parent. |
| `https://ror.org/042967d53` | El Asher University | Current/historical educational status versus the not-yet-defined study period. |
| `https://ror.org/03dtnq041` | Arab Academy for Management, Banking and Financial Sciences | Institutional eligibility; degrees alone do not settle inclusion. |
| `https://ror.org/04w5f4y88` | Zewail City of Science and Technology | Correct university identity versus broader city/research complex. |
| `https://ror.org/0004vyj87` | Arab Academy for Science, Technology and Maritime Transport (AASTMT) | Academy eligibility and exact research-organization scope. |

**Actual ROR status audit:** All five are `active`. Across all **293** Egyptian organizations, **291 active**, **1 inactive**, **1 withdrawn**. None of the 69 accepted candidates had a non-active status in that audit. **Active is not sufficient proof of eligibility.**

**Evidence/policy artifacts:** `reports/ror_special_cases_policy_draft_round20.csv` and `reports/ror_scope_evidence_proposals_round20.csv`. The latter assigns two cases `eligible_pending_team_approval` and three `manual_review`; it **does not** change Round 20's five `needs_review` decisions. Exact scope rules are set out in the separate supplied `Project23_Phase1_University_Scope_Rules.md` (proposed for team agreement).

**Unresolved dependency:** `config.yaml` still has `collection.start_year` and `end_year` set to `null`, along with other collection-strategy settings. We did not invent a collection period or make historical-status decisions that depend on it.

### Stage 14 — Evidence quality: important limitation discovered and logged

A Round 20 QA pass found that **197 of 219 excluded cases** initially had **ROR-only evidence URLs**. ROR is useful for metadata, but it is not by itself independent external proof of the legal/academic status of an institution.

**Resolution taken:** An additional five-record external-evidence review was written to `reports/ror_exclusion_evidence_addendum_round20.csv`, including examples of a school, research centers, a government education center and a teaching hospital. Round 20 original decisions remained unchanged.

**Still unresolved:** The five-record addendum does **not** prove that all **197** ROR-only exclusion cases were independently verified. Keep this limitation explicit in the evaluation report. If team standards demand independent proof for every exclusion, that requires an additional evidence-review effort and agreement on its extent.

### Stage 15 — Enhancing `src/files.py` with automated tests

The module was tested for download integrity, hash verification, manifest-compatible metadata, JSON record iteration, conversion, export protection, and source reproduction. It intentionally avoids replacement of already existing output. This matters for a team repository with shared work.

**Observed milestones:** tests increased through **119 → 122 → 127 → 132 → 138 → 142 → 147 → 153 → 156 → 160 passed** as more Member 1 tests and helpers were added. These are successive observed local snapshots, not ten different release versions.

**Real-data evidence:** Rebuilding Egyptian rows directly from the original ZIP JSON yielded **293**, compared with the existing CSV's **293**, with all **10 columns** and row values equal after stable `ror_id` ordering. An export check independently verified the ZIP SHA256 and matched the existing CSV.

### Stage 16 — `src/profiling.py`, the two charts and quality metrics

Implemented/used Member 1 profiling helpers including `profile_columns`, `profile_json_arrays`, `profile_dataset_structure`, `profile_organization_types`, `plot_missingness`, `plot_organization_types`.

**Verified chart outputs:**

- `reports/figures/member1_ror_missingness_before_cleaning.png` — built from all **293** records, validated as PNG (**44,148 bytes** in the recorded run).
- `reports/figures/member1_ror_organization_types_before_cleaning.png` — nine overlapping ROR types, validated as PNG (**43,192 bytes** in the recorded run).

**Numeric/date ranges:** All ten interim columns were read as strings, so standard numeric/datetime min/max were **not applicable to this schema**; the profile reported that rather than inventing numerical ranges.

**Scope restriction:** These are **Member 1 source-baseline charts**. They do not claim to be the six final integrated analytical charts owned by the wider project.

### Stage 17 — Adding runnable learning/review artifacts

Added a collection of new, non-overwriting files for a section-by-section explanation and repeatable checks:

```text
docs/member1_phase1_walkthrough.md
docs/member1_run_evidence.md
notebooks/member1_phase1_ror_lab.ipynb         # original notebook; later superseded
scripts/__init__.py
scripts/member1/__init__.py
scripts/member1/snapshot_check.py
scripts/member1/extraction_check.py
scripts/member1/profile_check.py
scripts/member1/university_review_check.py
scripts/member1/quality_report_generate.py
reports/data_quality_report_member1_updated.md
```

**Installation issue.** The initial Python installer command failed with `can't open file 'C:\\install_member1_additions.py'`: the PowerShell `$review`/`$installer` path variable had not been correctly set in that session. After extracting the ZIP, defining the actual installer path, running preflight (**11 new files**), and using `--apply`, the additions appeared in the project. All checks subsequently passed.

### Stage 18 — Running the four specific Member 1 scripts

Executed these modules from the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.snapshot_check
.\.venv\Scripts\python.exe -m scripts.member1.extraction_check
.\.venv\Scripts\python.exe -m scripts.member1.profile_check
.\.venv\Scripts\python.exe -m scripts.member1.university_review_check
```

**Results:** snapshot hash and ZIP members passed; raw extraction reproducibility passed; quality profile passed; university-review audit passed; project tests passed with **160** in the recorded combined run.

### Stage 19 — Manifest discovery, creation and shared-validator integration

**Initial issue:** `data/raw/MANIFEST.csv` did **not** exist and was not tracked by Git. We verified its absence before creating it, so no teammate entry was removed.

**Created:** a new `data/raw/MANIFEST.csv` with columns:

```text
file,source_url,retrieved_at_utc,sha256,rows,notes
```

**Recorded snapshot:** **one** immutable ROR ZIP entry, **152,297** original global records (not the 293 Egypt subset), the verified SHA256 and Zenodo record URL.

**Timestamp accuracy:** `retrieved_at_utc` is an **explicit estimate** based on the file's local `LastWriteTimeUtc` (**2026-11-29T15:48:14+00:00**), not an independently verified HTTP retrieval timestamp. This uncertainty is included in the manifest notes; do **not** present it as exact download timing.

**Shared integration:** Called the existing `src.validation.check_manifest_integrity` without editing `src/validation.py`. **11 out of 11 checks passed**, including columns, non-empty values, UTC format, safe paths, unique registered paths, file SHA256 and registration. `raw_ref.file` checks also confirmed **all 293 organization rows** and **all 69 current university rows** refer to registered raw source(s).

**Future coordination:** Additional team raw snapshots must be registered by their owners, coordinating with the shared Manifest; Member 1 must not fill in entries for sources not yet produced by other people.

### Stage 20 — Creating the actual 69-row university handoff

**Action.** Created `data/interim/ror_universities.csv` **exclusively** from the **69** accepted ROR IDs in `reports/ror_university_review_round20.csv`, using original interim source rows and all **10** contract columns. Compared it with `data/interim/ror_universities_draft_round17.csv` and confirmed equal rows/content after stable sorting.

**Checks:** **69 unique ROR IDs**; subset of **293** Egyptian organizations; all country codes `EG`; no intersections with the **five** pending IDs; parsable `raw_ref` with correct source ID; no prior file overwritten.

**Classification:** **Provisional handoff**. The file exists at the contract path, but its completeness as the *final* university roster depends on team decisions about the pending five and external unmatched institutions.

### Stage 21 — Repairing stale quality and source-evaluation reports

**Problem.** `reports/data_quality_report.md` and `reports/source_evaluation.md` still described **Round 11** (**69 accepted / 13 excluded / 211 needs review**), even though Round 20 was already **69 / 219 / 5**. Keeping both sets without context would mislead reviewers.

**Resolution.** Preserved originals and created newer artifacts:

```text
reports/data_quality_report_member1_updated.md
reports/data_quality_report_member1_round20_handoff.md
reports/source_evaluation_member1_round20_handoff.md
```

**Updated content:** missingness, nested JSON quality, overlapping type counts, current review totals, five special cases, scope caveats, verified manifest, handoff data path, figures and lack of downstream cleaning results.

**Important:** The old drafts remain physically on disk, but should not be presented or staged as authoritative final reports.

### Stage 22 — Reproducibility / contract / handoff audits

**Contract & handoff audit:** `docs/data_contracts.md` requires a **ten-column** university table with `ror_id` as key, referencing organizations, and a raw snapshot registered in the Manifest. The current 69-row handoff met the checked structural requirements.

**Reproduction audit:** Reread original JSON records from the ZIP, reproduced the **293** Egyptian ROR IDs, reconstructed the **69** accepted IDs from the review table, and compared the output row-for-row to `ror_universities.csv`. **Passed.**

**Notebook structure check:** Initially **27 cells total** (13 code, 14 Markdown). Documentation/scripts existence checks passed. At that point the notebook's *structure* was validated, but **not** yet actual cell execution.

### Stage 23 — Fixing and executing the Jupyter notebook

**Problem A — missing dependency:** The first notebook-execution attempt failed with `ModuleNotFoundError: No module named 'IPython'` because the `.venv` did not contain notebook support.

**Fix:** Installed `ipython`, `ipykernel`, `nbclient`, `nbformat` inside `.venv`, and registered local kernel `member1-phase1`.

**Problem B — real notebook syntax bug:** The notebook then reached a malformed `print` expression with a literal newline inside a quoted string, raising `SyntaxError: unterminated string literal`. The intended code was:

```python
print('\nUnique non-null per column:')
```

**Fix:** Replaced **exactly one** malformed string, validated syntax for **all 13 code cells**, executed a separate in-memory notebook with `NotebookClient`, and saved a **new** notebook only after successful execution:

```text
notebooks/member1_phase1_ror_lab_validated.ipynb
```

**Result:** **13/13 code cells executed; 0 errors**; original notebook unchanged. The correction script reported **physical cell 11**, not “code cell 11”; preserve that distinction when discussing the trace.

**Non-blocking warnings:** Windows `Proactor`/`zmq` event-loop and notebook kernel's unencrypted local TCP warnings appeared. These were not the failure cause; keep notebook execution local, and do not describe such a kernel as securely exposed over an untrusted network.

### Stage 24 — Fixing stale wording in the generated report

**Problem.** The first generated quality report correctly measured **69 / 219 / 5** but still said that the **shared Manifest was pending**, which was now false.

**Fix:** Created an additional non-overwriting generator `scripts/member1/quality_report_generate_verified.py`. It runs the original report generator logic, verifies current manifest and handoff data, replaces precisely the stale status phrase, and appends current handoff verification. It writes only to a new path.

**Result:** `reports/data_quality_report_member1_verified_final.md` was created. Generator output reported **11 manifest checks**, **69 accepted**, **219 excluded**, **5 pending**, and `VERIFIED REPORT GENERATION: PASSED`.

**Caution:** The original `scripts/member1/quality_report_generate.py` may still have older wording. The **verified wrapper** is the chosen path for the handoff report until the team agrees on any consolidation.

### Stage 25 — Last reported Final Delivery Audit

**Recorded latest tests:** `160 passed in 5.27s` from `\.venv\Scripts\python.exe -m pytest -q`.

**Recorded checks:** All **16** required delivery paths existed; **293** organizations, **69** accepted universities, **five** pending; validated notebook syntax; verified final quality report; `FINAL DELIVERY FILE AUDIT: PASSED`. The audit did not modify project files.

**Two unresolved documentation references** were identified:

```text
docs/member1_phase1_walkthrough.md
docs/member1_run_evidence.md
```

Both still reference `notebooks/member1_phase1_ror_lab.ipynb` (the **original faulty notebook**) rather than `notebooks/member1_phase1_ror_lab_validated.ipynb`. **These references need to be updated safely before the final commit.** A passing Delivery Audit does not automatically fix them.

**Git state:** The Member 1 deliverables were shown as **untracked (`??`)**. The output did **not** show that a commit, push or pull request had happened. No bulk `git add .` was performed.

---

## 2. Consolidated troubleshooting register — error, root cause, resolution, evidence

| ID | Symptom / error | Root cause | Fix and lesson | Verification / state |
|---|---|---|---|---|
| T01 | PowerShell `cd /d` positional parameter error | Copied `cmd.exe` syntax into PowerShell | Use `Set-Location` / `cd` with quoted path and no `/d` | Repository entered and cloned |
| T02 | `re.error: nothing to repeat` (two positions) | Invalid/mixed Unicode/regex pattern after paste | Repair regex, use Unicode escape for Arabic word; only discover candidates | Subsequent candidate analysis ran |
| T03 | `Out-File ... -NoClobber` says `src/files.py` exists | Intended collision prevention | Inspect existing module and add only scoped functions; don't force overwrite | Module tests later pass |
| T04 | `ImportError: ror_record_to_row` | Converter not yet exported by `src.files` | Add real converter and test source schema | 293 × 10 CSV reproducible |
| T05 | `KeyError: 'name_ar'` | Raw/flattened dataframe queried using interim column name | Inspect actual columns; use converted interim data | Corrected inspection and later review pass |
| T06 | PowerShell parser errors after pasted `file,source_url,...` or divider | Terminal treated plain text as commands | Use a correctly delimited Python here-string / quoted strings | Later scripts run; not a data defect |
| T07 | `C:\\install_member1_additions.py` missing | `$installer` / `$review` not initialized to extracted ZIP location | Extract to known directory, set variables, use installer dry-run | Preflight 11 new files; apply complete |
| T08 | Missing `data/raw/MANIFEST.csv` | Manifest not created yet | New exclusive file with required schema and verified ZIP hash | 11/11 shared validations pass |
| T09 | Uncertain `retrieved_at_utc` | Original HTTP timestamp wasn't stored | Record filesystem-derived estimate and explicitly label it | Manifest accepted, limitation documented |
| T10 | Old `69 / 13 / 211` report counts | Drafts were written at Round 11, before Round 20 | Preserve drafts; create up-to-date Round 20 versions | Final report shows 69 / 219 / 5 |
| T11 | Notebook `ModuleNotFoundError: IPython` | Notebook packages absent from `.venv` | Install IPython, kernel and notebook client into the venv | Notebook advances to code execution |
| T12 | Notebook `SyntaxError: unterminated string literal` | Broken newline in quoted `print` | Replace one exact bad string; compile and execute all cells; save new notebook | **13/13 cells, 0 errors** |
| T13 | `Proactor` / ZMQ/TCP warning | Windows local Jupyter kernel environment | Treat as non-blocking environmental warnings; don't expose insecure kernel | Execution passed despite warnings |
| T14 | Generated report says shared Manifest pending | Generator template not updated after manifest creation | New verified generator wrapper, checks + precise status correction | `VERIFIED REPORT GENERATION: PASSED` |
| T15 | Docs still link old notebook filename | Corrected notebook was saved under a **new** filename | Create scoped updated docs / safely update refs before staging | **Still pending at this checkpoint** |
| T16 | Some exclusion evidence links ROR-only | Registry records are not independent legal/accreditation evidence | Create five-record evidence addendum; keep broader limitation visible | **Partial evidence enhancement; not complete resolution** |
| T17 | Five ambiguous ROR institutions | Eligibility/identity/period rules need team policy | Keep `needs_review`, document evidence and handoff limitation | **Pending team agreement** |
| T18 | Many `??` files and multiple report drafts | Work not yet staged, and history kept non-destructively | Stage **explicit selected files only** after review | **Commit/PR pending** |

**What makes a fix convincing:** Provide the original error, a root-cause explanation, the smallest scoped change, then an observed passing test (not just a “looks fixed” claim).

---

## 3. Exact data and quality snapshot for viva / review

### 3.1 Source and dataset facts

| Property | Evidence-backed value |
|---|---|
| ROR data release | `v2.16`, 2026-11-19 |
| Zenodo record | `https://zenodo.org/records/24378467` |
| Raw ZIP path | `data/raw/ror/v2.16-2026-11-19-ror-data.zip` |
| Original global source records | **152,297** |
| Egyptian organizations | **293** |
| Interim columns | **10** |
| Unique `ror_id` | **293** |
| Duplicate `ror_id` | **0** |
| Country-code exceptions | **0** (all EG) |
| Invalid nested arrays in tested fields | **0** |
| Invalid `raw_ref` / source-ID mismatch | **0 / 0** |
| Current accepted university candidates | **69** |
| Excluded organizations | **219** |
| Pending university policy decisions | **5** |
| Recorded ROR status split | **291 active / 1 inactive / 1 withdrawn** |
| Current accepted with non-active ROR status | **0** |
| Registered raw snapshots in Manifest | **1** (ROR only, at this checkpoint) |
| Shared Manifest validation | **11/11 passed** |
| Validated notebook code execution | **13/13 passed** |
| Latest project test run | **160 passed in 5.27s** |

### 3.2 What was / was not cleaned

**Done:** extraction, schema conversion, key/null/duplicate/type profiling, source traceability, a reviewed provisional selection and raw snapshot integrity.
**Not done by Member 1:** deduplication/matching of *scholarly works*, author-affiliation resolution, final cross-source university matching, publication-level cleaning, and post-cleaning metrics. Those depend on the respective members' datasets and decisions.

### 3.3 The reason for every significant conservative decision

- Keep **all 293** Egyptian organizations in the full extraction; a university shortlist does **not** replace the source organization table.
- Keep **five** unresolved institutions outside the 69-row handoff until team agreement; do not infer approval from `active` status or a degree-granting claim.
- An ROR `education` type is **126**, but it is not a confirmed-university count.
- Keep **unmatched** universities documented rather than inventing identifiers.
- Preserve `raw_ref` pointing to the original ZIP to enable audit/reconstruction.
- Do not turn missing preferred-language names into made-up labels.
- Do not claim independent external evidence for all exclusions when that has not been established.
- Do not count any source as having **zero** papers just because it does not appear in a limited preliminary extraction.

---

## 4. File inventory: what was created, what is current and what is history

### 4.1 Primary current outputs (candidate Git review set)

```text
# Member 1 source code and tests
src/files.py
src/profiling.py
tests/test_member1_conversion.py
tests/test_member1_download.py
tests/test_member1_export.py
tests/test_member1_files.py
tests/test_member1_manifest.py
tests/test_member1_organization_types.py
tests/test_member1_profiling.py
tests/test_member1_profiling_plots.py
tests/test_member1_profiling_structure.py
tests/test_member1_ror.py

# Data and source provenance
data/interim/ror_egyptian_organizations.csv
data/interim/ror_universities.csv
data/raw/MANIFEST.csv
reports/ror_university_review_round20.csv
reports/ror_special_cases_policy_draft_round20.csv
reports/ror_scope_evidence_proposals_round20.csv
reports/ror_exclusion_evidence_addendum_round20.csv

# Current report/figures
reports/data_quality_report_member1_verified_final.md
reports/source_evaluation_member1_round20_handoff.md
reports/figures/member1_ror_missingness_before_cleaning.png
reports/figures/member1_ror_organization_types_before_cleaning.png

# Explanation, check scripts and corrected notebook
docs/member1_phase1_walkthrough.md
docs/member1_run_evidence.md
docs/member1_phase1_complete_worklog.md  # THIS DOCUMENT after placement
notebooks/member1_phase1_ror_lab_validated.ipynb
scripts/__init__.py
scripts/member1/__init__.py
scripts/member1/snapshot_check.py
scripts/member1/extraction_check.py
scripts/member1/profile_check.py
scripts/member1/university_review_check.py
scripts/member1/quality_report_generate.py
scripts/member1/quality_report_generate_verified.py
```

**Review choices before staging:** `data/raw/ror/v2.16-2026-11-19-ror-data.zip` is the true source snapshot and must remain locally preserved. Whether to include it in Git, external data storage, or reproducible download instructions is a **team repository policy decision**. Do **not** make the choice automatically just because it is large or small. The shared Manifest is in the candidate list because this is the one ROR entry created by Member 1, but future team entries require coordinated updates.

### 4.2 Historical / intermediate files to keep locally but usually not stage as final evidence

```text
reports/ror_university_review_draft.csv
reports/ror_university_review_round1.csv ... round19.csv
# round20 is the current reviewed version

data/interim/ror_universities_draft_round17.csv
reports/data_quality_report.md
reports/data_quality_report_member1_updated.md
reports/data_quality_report_member1_round20_handoff.md
reports/data_quality_report_member1_regenerated_round20_check.md
reports/source_evaluation.md
notebooks/member1_phase1_ror_lab.ipynb
```

**Note:** Keeping history does not mean deleting these or committing all of them. If the instructor/team values review evolution, consider a compact approved history archive or separate commit, not an accidental blanket add. Never delete teammates' work.

### 4.3 External supporting materials

- `Windows PowerShell 5(1).docx`: evidence of the command-by-command work, but a very large personal local transcript, **not part of the recommended Git staging set**. It may contain absolute machine paths and repetitions; review any logs for private information before sharing.
- `Project23_Phase1_University_Scope_Rules.md`: proposed scope-policy guide provided separately, **not proof of team approval**. Add to the repo only if the team agrees on the destination and version.
- `docs/data_contracts.md`, `src/pipeline.py`, `src/validation.py`: team-owned interfaces **read/used but not modified** as part of these Member 1 deliverables.

---

## 5. Reproducing the work on Windows PowerShell

All commands below are intended for the **repository root** and its **Python 3.11 `.venv`**. They read/reuse current project artifacts; the report-generation example creates a **new** output file.

### 5.1 Confirm isolated branch and environment

```powershell
git branch --show-current
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
git status --short
```

Expected working branch is `feature/member1-files`.

### 5.2 Re-run Member 1 validation scripts

```powershell
.\.venv\Scripts\python.exe -m scripts.member1.snapshot_check
.\.venv\Scripts\python.exe -m scripts.member1.extraction_check
.\.venv\Scripts\python.exe -m scripts.member1.profile_check
.\.venv\Scripts\python.exe -m scripts.member1.university_review_check
.\.venv\Scripts\python.exe -m pytest -q
```

Expected previously observed test result: `160 passed`. The actual value may change as teammates' code changes; report the value **actually seen on the latest run**, not this historical count as a guarantee.

### 5.3 Verify shared Manifest from its actual validator

```powershell
@'
from pathlib import Path
import pandas as pd
from src.validation import check_manifest_integrity
m = pd.read_csv('data/raw/MANIFEST.csv', dtype='string', keep_default_na=False)
checks = check_manifest_integrity(m, str(Path.cwd()))
for check in checks:
    print(check.name, check.passed, check.reason)
assert len(checks) == 11
assert all(check.passed for check in checks)
print('MANIFEST VALIDATION: PASSED')
'@ | .\.venv\Scripts\python.exe -
```

This runs against the current shared `src.validation`; avoid editing that module to make a check pass.

### 5.4 Generate a fresh checked report without overwriting an earlier one

```powershell
$output = 'reports/data_quality_report_member1_verified_rerun.md'
if (Test-Path -LiteralPath $output) { throw 'Output already exists' }
.\.venv\Scripts\python.exe -m scripts.member1.quality_report_generate_verified --output $output
```

### 5.5 Notebook execution evidence

The corrected notebook already passed **13** real code cells in the `member1-phase1` local kernel. Re-executing with `nbclient` is a separate check from simply verifying that its JSON has the right number of cells. Keep the original source notebook untouched.

### 5.6 Git review and safe commit principles (NOT YET EXECUTED)

```powershell
git branch --show-current
git status --short
git diff --check
# Review the explicit proposed list, then stage selected Member 1 paths ONLY.
# Do NOT run 'git add .' blindly.
git diff --cached --name-status
git diff --cached --check
```

**Important:** `git diff --check` on its own does not validate **untracked** files; those become visible in a staged diff only *after explicit staging*. Do not commit before checking filenames and any accidentally included secret/raw file.

---

## 6. Outstanding issues and gates before the handoff/PR

| Priority | Task / open decision | Ownership / safe action | State |
|---|---|---|---|
| P0 | Correct old notebook links in `docs/member1_phase1_walkthrough.md` and `docs/member1_run_evidence.md` | Member 1; scoped edit after inspecting current contents. Point to `member1_phase1_ror_lab_validated.ipynb`. Preserve originals or make verified copies. | **Open** |
| P0 | Decide five pending institutional cases | Team Leader / M1 plus M3/M4; consult M2 for research-attribution cases. Record decision/evidence; do not silently accept. | **Open / team decision** |
| P0 | Confirm the research collection period (`start_year`/`end_year`) | Team-level requirement; needed to judge historical institutions and publication inclusion | **Open / team decision** |
| P1 | Review independent evidence sufficiency for excluded institutions | M1 proposes evidence review/threshold; team confirms standard; existing five-record addendum is partial | **Open / quality caveat** |
| P1 | Verify notebook dependencies/reproducible setup instructions | Member 1 documents `ipython`, `ipykernel`, `nbclient`, `nbformat` need or coordinates requirements changes with owner | **Open / documentation** |
| P1 | Check report/internal doc references and decide canonical output versions | Member 1; stage current versions, not stale drafts | **Open / final consistency** |
| P1 | Resolve how the raw ROR ZIP should be shared/published | Team repository policy: Git / data storage / reproducible source instructions; preserve local raw | **Open / team decision** |
| P1 | Review stage list and run final tests, commit to feature branch, create PR | Member 1, after local review; never push directly to `main` | **Not yet done** |
| External | After-cleaning stats and integrated dataset metrics | Depends on Members 2/3/4/5/6 outputs | **Outside current M1 control** |

**Phase 1 is technically strong but should not be called “fully finished and approved” while the above gates remain.** The distinction between “working code” and “approved scope / submitted PR” must remain explicit.

---

## 7. Suggested defense / demonstration narrative

You can use the following order to explain **what you did**, **why it matters**, and **how it was tested**:

1. **Repo and team ownership.** “I worked on `feature/member1-files`, merged the shared scaffold by fast-forward, and did not rewrite teammates' modules.”
2. **Environment.** “I used Python 3.11 in an isolated venv to match the project configuration and ran a working baseline suite.”
3. **Source selection.** “I selected a versioned ROR v2.16 dump and verified file integrity with published MD5 and local SHA256.”
4. **Raw-to-interim ingestion.** “I extracted organizations with an Egyptian ROR location, yielding 293 records with 10 contract columns and traceability to original JSON positions.”
5. **Quality.** “I profiled missing names, nested arrays, key uniqueness and overlapping types; these distinguish true missingness from empty arrays or unmapped source fields.”
6. **University review.** “I did not equate ‘education’ with ‘university’. I ran 20 preserved review rounds; the present result is 69 accepted, 219 excluded and five for team decision.”
7. **Provenance.** “The source is in a Manifest with a verified checksum, and all organization/university `raw_ref` entries point to registered raw data.”
8. **Reproducibility.** “I reproduced all 293 Egyptian source IDs and all 69 current handoff rows from raw source plus review decisions, executed 13/13 notebook code cells, and ran 160 tests successfully.”
9. **Troubleshooting.** “I fixed regex/Unicode and schema-shape errors, added missing helper functions, installed notebook dependencies, repaired a malformed notebook string, and corrected stale report status wording.”
10. **Limitations and handoff.** “The five institutional cases, historical study period and independent evidence sufficiency are explicit unresolved decisions; API extraction, final matching and after-cleaning statistics belong to the other members.”

### Quick questions the instructor may ask (and defensible answers)

**Q: Why are there only 69 universities if ROR says 126 `education`?**
A: `education` is an organization *type* shared by schools, institutes, academies and other bodies. The 69 figure comes from the **reviewed inclusion process**, not a direct type count. Five potentially eligible institutions are separately under review.

**Q: Why do 26 records lack both `name_ar` and `name_en`?**
A: Those specific preferred-language fields are absent under the mapping. Original ROR names/other labels may still exist; we did not invent labels.

**Q: Is missing `former_names` proof that none of the institutions changed name?**
A: No. The extraction did not map an explicit historical-name field into that column; this is a mapping limitation.

**Q: Can you recreate the CSV from the original source?**
A: Yes. The raw ZIP's checksum and JSON extraction were verified; 293 source rows/10 columns matched the interim data. University selection was reconstructed from accepted Round 20 ROR IDs and matched the 69-row handoff.

**Q: Why is the Manifest time an estimate?**
A: The original HTTP retrieval timestamp was not preserved. We included a local filesystem timestamp **with an explicit uncertainty note**, rather than falsely claiming a precise original download time.

**Q: Are all excluded institutions independently verified?**
A: No such claim is made. QA revealed 197 ROR-only excluded-evidence links; an external addendum covers five notable cases, and the remaining broader evidence-quality limitation is documented.

**Q: Is `ror_universities.csv` final?**
A: It is the contract-path **provisional** handoff of 69 reviewed accepted candidates, with no pending IDs. Team approval of five special cases may change the ultimate roster.

**Q: Did you complete the entire pipeline alone?**
A: No. I own Member 1's files/profiling/handoff portion; I checked compatibility with shared validators/contracts without implementing other members' owned stages.

**Q: Are the 160 passing tests enough?**
A: They show current automated checks passed locally. They do not resolve institutional policy questions, the study period or PR review. Those are separate gates.

---

## 8. Minimal, precise handoff message to the team

> Member 1 / Phase 1 technical outputs have been locally validated. ROR v2.16 is checksum-verified; 152,297 global source records yielded 293 Egyptian organizations. The provisional university handoff contains 69 unique accepted ROR IDs with 10 contract columns. Current Round 20 review is 69 accepted, 219 excluded and five pending policy decisions. The ROR raw snapshot is registered in `data/raw/MANIFEST.csv`; all 11 shared manifest validation checks and tested raw-reference traceability checks passed. The corrected notebook executed all 13 code cells; the latest whole-project test run passed 160 tests. Before finalizing the roster or PR, we need team decisions on the five special institutions, collection period and evidence threshold, plus two documentation-reference corrections and explicit Git staging review. No other member's owned implementation was changed by these Member 1 steps.

---

## 9. Evidence map and change-log maintenance

| Milestone to demonstrate | Search phrase / artifact from terminal history |
|---|---|
| Initial branch and sync | `git switch --track`, `git merge --ff-only origin/main` |
| Python baseline | `Python 3.11.9`, `119 passed` |
| Download | `Version: v2.16`, `MD5 verified`, `SHA256:` |
| Egyptian extraction | `Total rows: 293`, `=== ROR CSV CREATED ===` |
| Names/types | `=== ROR COLUMN PROFILING ===`, `=== ROR MISSINGNESS PROFILE ===` |
| Review journey | `=== UNIVERSITY REVIEW ROUND 1 ===` ... `ROUND 20` |
| Exclusion evidence limitation | `=== EVIDENCE QUALITY BY STATUS ===`, `197` |
| Raw export comparison | `=== REAL ROR CSV EXPORT TEST ===` |
| Profiling charts | `=== MISSINGNESS FIGURE ===`, `=== ORGANIZATION TYPE FIGURE ===` |
| Packaged review helpers | `Preflight OK: all 11 files are new` |
| Special cases and status | `=== SCOPE POLICY AUDIT ===`, `=== SCOPE EVIDENCE FILE ===` |
| Manifest | `=== PHASE 1 MANIFEST ===`, `=== SHARED MANIFEST VALIDATOR ===` |
| Handoff | `=== UNIVERSITY HANDOFF RESULT ===` |
| Real source reconstruction | `=== PHASE 1 - REPRODUCIBILITY AUDIT ===` |
| Notebook syntax/repair | `SyntaxError: unterminated string literal`, `NOTEBOOK REPAIR & EXECUTION: PASSED` |
| Report generator | `VERIFIED REPORT GENERATION: PASSED` |
| Last project suite and audit | `160 passed in 5.27s`, `FINAL DELIVERY FILE AUDIT: PASSED` |

**Maintenance rule:** When a new change is actually made, append a dated entry containing (1) what changed, (2) why, (3) exact files touched, (4) tests run and their actual results, and (5) whether it affects team scope. Do not retroactively label pending team decisions as approved.

### Post-checkpoint changes (append new rows only)

| Date (UTC) | Change | Files | Evidence / tests | Team approval needed? |
|---|---|---|---|---|
| 2026-11-30 | Round 21 eligibility and reporting update | Official university list, review, decisions, unmatched, scripts, reports, tests | 163 tests passed; 11 manifest checks passed | Two institution-specific reviews and downstream research dates remain outstanding |

---

*Prepared from the recorded 29–30 November 2026 PowerShell work and conversation-level outputs. Counts, success messages and failures are historical observations, not fresh execution inside the repository. Keep this documentation separate from the large raw PowerShell transcript; do not include private machine logs in a public pull request without review.*


## 8. Round 21 implementation and follow-up, 2026-11-30

### Stage 26 — Eligibility rules applied to actual ROR institutions

- Started with the 293 Egyptian ROR organizations from release v2.16 (2026-11-19).
- Round 20: 69 accepted, 219 excluded, 5 pending; kept intact as historical source evidence.
- Confirmed the Egypt-located ROR records for Arab Open University (`037bdd431`),
  AASTMT (`0004vyj87`) and the Arab Academy for Management, Banking and Financial
  Sciences (`03dtnq041`); classified those three as `accepted` in Round 21.
- Round 21: **72 accepted / 219 excluded / 2 needs_review = 293**.
- Zewail City (`04w5f4y88`) remains under review for correct university identity
  and research-city attribution; El Asher University (`042967d53`) remains under
  review for independently confirmed historical activity and collection dates.
- Hurghada University was recorded separately as `unmatched` with a blank ROR ID.
  Its listing is supported by the Supreme Council of Universities' official
  government-universities page; a ROR match was not inferred or invented.

### Stage 27 — Safe promotion and data contract checks

- `data/interim/ror_universities.csv` increased by exactly **three rows**;
  all 69 previously accepted rows and the existing ten-column schema were preserved.
- `reports/ror_university_review_round21.csv` contains all 293 ROR entities.
- `reports/ror_scope_decisions_round21.csv` documents decisions and evidence
  for the five named institutions; `reports/ror_unmatched_universities_round21.csv`
  tracks the unmatched institution outside the ROR denominator.
- The team-owned contracts, manifest and pipeline were not modified.

### Stage 28 — Generators, report verification and regression tests

- Updated Member 1-only scripts to use the Round 21 review and current accepted CSV.
- Generated `reports/data_quality_report_member1_verified_round21.md` from the
  current data; manifest integrity checks passed **11/11**.
- Updated the university review audit and added
  `tests/test_member1_round21_review.py` to assert membership, pending records,
  separate unmatched record and verified quality-report totals.
- Full shared test suite observed on the local branch: **163 passed**.
- Created `docs/member1_round21_scope_handoff.md` with the adopted scope instructions,
  actual per-institution decisions and specific pending evidence checks.

### Stage 29 — Version-control history and documentation reconciliation

- Original Phase 1 work was committed and pushed as `7d1d3e7` (36 files).
- Round 21 was committed and pushed as `a7cee37` (10 changed/new files).
- Both commits target `feature/member1-files`; neither was a direct push to `main`.
- This follow-up updates the current source-evaluation report and explanatory
  documents, corrects the official evidence link for Hurghada University,
  and reruns the notebook against Round 21. Historical Round 20 content remains
  readable and is marked as historical.

### Remaining boundaries / not claimed as finished

- Two institution-specific ROR reviews remain open (Zewail City and El Asher).
- No final research collection date window was supplied to Member 1.
- OpenAlex/Crossref publication collection, Wikipedia scraping, research attribution,
  cross-source matching, cleaning and after-cleaning metrics belong to the
  responsible teammates or require their downstream files.
- `reports/source_evaluation.md` and `reports/data_quality_report.md` are
  team-level submission paths; do not overwrite teammate files without agreement.

**Current handoff index:** `docs/member1_current_handoff_index.md`.
**Current report:** `reports/data_quality_report_member1_verified_round21.md`.
**Current evaluation:** `reports/source_evaluation_member1_round21_handoff.md`.

## 11. V5 — final independent Member 1 corrections, 2026-12-01

> This is a **new chronological entry**, not a rewrite of Round 1–21.
> Older counts (69 universities / five pending and 160/163 tests) remain
> historical checkpoints; they are not the current acceptance result.

### Stage 30 — Integrate the team baseline without altering Member 6 code

- Fetched `origin/main` at `7fe1b76` (Member 6 PR #7), then merged it on
  `feature/member1-files` as local merge commit `9ec3ee0` with no conflicts.
- The incoming files concerned `src/logging_utils.py`, `src/pipeline.py`,
  `src/validation.py` and Member 6 tests. No manual rewrite of them.
- The combined test suite before V5 patches passed **236 tests** on the
  owner's Python 3.11 environment; `pip check` passed.

### Stage 31 — Implement V5 corrective work by finding

- **M1-001:** `former_names` remains null when the pinned ROR name types do not
  expressly identify historical names. Do not silently reclassify aliases.
- **M1-002:** the original ROR MANIFEST retrieval time remains labeled an
  estimated filesystem mtime; future acquisitions can record real UTC time.
- **M1-003:** new Member 1 immutable snapshot/byte-hash and sequential manifest
  registration helpers preserve existing entries and reject hash conflicts.
- **M1-004:** canonical project-relative paths and compact raw JSON refs
  support stable references and reject outside-root paths.
- **M1-005:** official shared report paths were untracked/occupied on the owner's
  machine. Current **ROR-only Member 1** reports remain at the authorized
  fallback names under `reports/`; M6 owns later team-level consolidation.
- **M1-006/007:** `regenerate_v5.py` recreates the 293 Egyptian ROR rows and the
  72 provisional university candidates from pinned ZIP and explicit review
  decisions, in a separate folder. 219 excluded / 2 pending; Hurghada stays
  unmatched outside that count, and disputed acceptance remains provisional.
- **M1-008:** `reusable_profile.py` produces machine-readable real ROR profiles
  and labeled synthetic future-source before/after examples, not fabricated
  real OpenAlex/Crossref/Wikipedia or post-cleaning statistics.
- **M1-009:** historical reports kept, no change needed.
- **M1-010:** verified report fails on mismatched candidate names/raw locators,
  not just changed ROR IDs or registered file names.
- **M1-011:** profile checks now reject missing required JSON arrays and
  missing or non-EG country codes, while valid empty `[]` is allowed.
- **M1-012:** Member 1 CLI validation uses explicit exceptions so optimized
  Python (`-O`) cannot bypass verification.
- **Codex M1-05:** documented unsupported hard-link filesystem behavior and
  preserved immutable exclusive raw publication without an unsafe fallback.

### Stage 32 — Run actual acceptance on the owner's merged checkout

- Full combined V5 regression: **251 passed**; `pip check`: no broken requirements.
- Original ROR ZIP SHA256 before/after offline regeneration:
  `40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`.
- Extraction comparison: **293 × 10**; university review **72 accepted, 219
  excluded, 2 pending**; verified staged report passed **11 manifest checks**.
- Fresh isolated offline generation and `--verify-existing` repeat-run passed;
  the last good official files and raw ZIP were not replaced.
- Reusable profiling ran against the **real** ROR 293-row input and an
  explicitly **synthetic** OpenAlex same-source before/after fixture.
- V5 run evidence: `docs/member1_v5_execution_evidence.md`.

### Stage 33 — Final handoff and what remains outside Member 1

- Finding-by-finding explanation, downstream helper signatures, examples and
  actual reproduction commands: `docs/member1_v5_final_handoff.md`.
- Reusable code: `src/files.py`, `scripts/member1/regenerate_v5.py` and
  `scripts/member1/reusable_profile.py`; new tests and labeled fixtures are
  under `tests/`.
- The two identity/historical-date reviews (Zewail City and El Asher University)
  remain open, as does separate Hurghada cross-source matching. The research
  period and real future-source ingestion remain M6-coordinated dependencies.
- This entry documents **locally verified, staged V5 work**, not proof of its
  future GitHub push or approval by the Team Leader. Preserve drafts locally.

### Worklog maintenance for every future update

Keep the append-only chronology above. For each new change, add the actual date,
files, reason, tests, and impact on the team. Refresh the **current** status in
`docs/member1_current_handoff_index.md`, the current reproducibility commands
in `docs/member1_phase1_walkthrough_final.md`, and test results in
`docs/member1_run_evidence_final.md`. A generated report must be regenerated
from data rather than manually rewriting numbers. M6 owns shared README,
contracts, official reports and downstream integration.

## V5-A01–A05 targeted acceptance addendum

**2026-12-02 — Follow-up after independent review of commit `ef69782`, PR #6.**
All 251 baseline tests and pinned ROR reproduction had passed. The leader's
new isolated edge-case review identified five issues; code changes were scoped
only to Member 1 and existing ROR data were preserved:

- V5-A01: reject unrelated malformed MANIFEST rows before registration/reuse.
- V5-A02: serialize shared HTML table/row raw references as well as ROR ZIP locators.
- V5-A03: enforce all ten canonical candidate columns before verified reporting.
- V5-A04: reject nonfinite numeric values, strict JSON, mixed ISO UTC dates.
- V5-A05: uniform per-run provenance; protect official reports against synthetic writes.

Added isolated regression fixtures, acceptance runner and updated M2/M3/M5/M6
handoff. No new ROR acquisition, university scope change, or team-owned module
edit. The current run evidence is `docs/member1_v5_targeted_execution_evidence.md`
(created exclusively after full checks pass), while the V5 251-test file remains
historical. PR #6 awaits Member 6 independent review and merge decision.

## M3 main integration — Member 1 ROR-only verification boundary

After integrating `main` at `8673a3e` into Member 1 as local merge
`cb30935`, a previously passing optimized verified report test failed:
`manifest_registered_files` reported three unregistered raw paths under
`data/raw/wikipedia/` (two HTML snapshots and a nested `MANIFEST.csv`).
Those files were introduced by the Member 3 PR #8; this is a **shared
inventory/integration** issue, not a change to Member 1's pinned ROR data.

Member 1 updated only `scripts/member1/quality_report_generate_verified.py`
to call `check_manifest_integrity` against a **complete isolated ROR-only
snapshot inventory** (temporary copies; no links). It still rejects changed
ROR hashes, malformed ROR metadata, symlinks, extra/unregistered ROR raw files,
invalid candidate rows or locators. It does not silently mark the global
cross-source raw inventory as valid. The report explicitly labels its manifest
check ROR-scoped; global MANIFEST completeness remains unresolved until Member
6 coordinates registration/validation for Member 3's Wikipedia snapshots.

Regression tests: `tests/test_member1_ror_manifest_scope.py` confirm the global
gate fails for unrelated Wikipedia files while ROR-only verification passes,
and ROR tampering, unregistered ROR files and missing ROR manifest records fail.
The existing V5-A01–A05 tests remain in scope.

**Post-merge evidence** (to be generated only by successful actual execution):
`docs/member1_v5_targeted_execution_evidence_merged_main.md`. This is distinct
from the earlier evidence file for the pre-integration 288 tests. Do not claim
the merged full suite passes until verified on Windows/Python 3.11.

Test command from repository root (use a NEW outside-Git stage directory):

```powershell
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_member1_ror_manifest_scope.py tests/test_member1_v5_targeted.py
& .\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -B -m scripts.member1.v5_targeted_acceptance `
    --stage "../Member1_V5_Merged_Stage_NEW" `
    --evidence "docs/member1_v5_targeted_execution_evidence_merged_main.md"
```

The public shared M3/M6 raw-manifest gate should **still report the three
unregistered Wikipedia paths** until Member 6 resolves the source registration
policy. No M3/M6 modules, raw files or shared manifest are changed here.

## Merged-main acceptance — actual Member 1 verification

- Current Phase 1 / Member 1 branch includes the Member 3 merge at
  `cb30935` (main `8673a3e`), with earlier focused corrections `adf3306`.
- The team-wide raw MANIFEST still has 3 unregistered Wikipedia paths;
  **this M3/M6 inventory issue remains open**. The Member 1 verified report
  checks a complete ROR-only inventory; it does **not** certify all team inputs.
- Acceptance runner now accepts exactly the previously approved original
  evidence filename and the immutable `docs/member1_v5_targeted_execution_evidence_merged_main.md`
  filename. Neither can overwrite a previous evidence file; all other paths fail.
- Actual successful Windows/Python 3.11 rerun after the merge:
  **37 focused A01–A05 tests passed**, **473 full-suite tests passed**,
  **4 skipped**, dependencies checked, ROR pinned SHA256 unchanged.
- Fresh isolated reconstruction and safe verify-existing repeat, staged report,
  optimized `python -O` report, real ROR profiling and synthetic-only profiling
  are documented in `docs/member1_v5_targeted_execution_evidence_merged_main.md`. The previous evidence file was preserved.
- Project data stay at 293 Egyptian organizations / 72 provisional candidates /
  219 excluded / 2 pending; unmatched Hurghada remains separate.
- Existing PR #6 requires Member 6 review/approval; no direct main edit or merge.
