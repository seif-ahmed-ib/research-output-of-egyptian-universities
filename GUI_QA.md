# Egyptian Research Atlas completion QA

The authoritative release was tested using `.venv\Scripts\python.exe`, Python 3.11.9, and Chrome 158. The server indexed the verified local release in 2.33 seconds during the recorded browser run.

| Check | Observed result |
|---|---|
| Full Python suite | 63 passed, including GUI API, allowlist, hash, optional-file and merge-trace checks |
| Startup and data counts | Loaded 65,074 publications, 72 scoped institutions and 89,382 links. Displayed 23 passing validations and zero pending matching decisions. |
| All ten navigation entries | Reached each saved view. Arabic university and publication tools remained usable. |
| Compliance | Filtered requirements by category, status and assigned member. Opened detailed criteria, document page, implementation, function and observed evidence. |
| Ingestion | Verified a selected registered raw payload in the browser. API regression also checked a compressed Crossref file and refused credentials, traversal and writes. |
| Pipeline | Exercised all eleven demos and opened exact read-only implementation excerpts. Both analytical and auxiliary joins are available in the evidence tabs. |
| Quality | Rendered before/after profiling, approval search, Arabic enrichment, cleaning changes, missing-value policy and rejected rows. |
| Figures and tracing | All six mandatory images loaded and the supplemental figure remained separate. A real DOI opened the merged trace and expanded raw JSON. |
| Presentation | Arrow keys traversed the eight guided stops. Fullscreen entry and exit worked in Chrome. |
| Missing-file handling | A separate browser instance served the regenerated core release from a copy without the matrix. Overview continued to work and compliance reported missing evidence. |
| Browser console and network | No console errors or off-origin page requests in the verification run. |

## Current screenshots

- [Academic compliance, 1920×1080](gui_screenshots/08-compliance-1920x1080.png)
- [Wrangling demonstrations, 1920×1080](gui_screenshots/09-demonstrations-1920x1080.png)
- [Official figures, 1920×1080](gui_screenshots/10-official-figures-1920x1080.png)
- [Arabic defense answers, 1920×1080](gui_screenshots/11-defense-1920x1080.png)
- [Acquisition evidence, 1366×768](gui_screenshots/12-ingestion-1366x768.png)
- [Research overview, 1366×768](gui_screenshots/13-overview-1366x768.png)

The GUI-only ZIP includes the interface, launcher and read-only reference documents. It uses the project’s existing source modules, generated outputs, raw data and local environment. See [the complete verification log](logs/final_verification.log) for computational-release evidence.

## Atlas 2.0 redesign acceptance

| Check | Result |
|---|---|
| Automated tests | 65 passed. New endpoint tests reconstruct university work sets and compare them with comparison, shared-record and network responses. Topic tests derive counts from the released bridge CSV and verify filtered drill-down and all 24 prepared journey stages. |
| Data integrity | SHA-256 comparison found zero added, removed or changed files across 841 paths under data, including raw, intermediate, rejected and final data. |
| Browser navigation | Chrome opened the research and evidence views. The comparison preset and shared-publication drill-down worked. The collaboration graph rendered, the topic explorer loaded and the builder exported a CSV. |
| Prepared defense material | Chrome opened all three journey examples and traversed all eight stages in each. All 18 default lab demonstrations, six team views and six official gallery entries loaded. The gallery enlargement was exercised. |
| Offline and credentials | Browser requests outside the local Atlas origin were blocked in QA. The existing allowlist tests denied direct access to the environment and configuration files and refused traversal through evidence endpoints. |
| Raw integrity shortcuts | Chrome independently displayed matching expected and actual hashes for the prepared ROR, Wikipedia, OpenAlex and Crossref files. |
| Presentation | Chrome entered and left fullscreen and traversed all eight guided stops with mouse clicks, including Restart. |
| Captures | [1920×1080 university comparison](gui_screenshots/atlas2-comparison-1920x1080.png) and [1366×768 collaboration network](gui_screenshots/atlas2-network-1366x768.png). |

### Interpretation and coverage

The dataset represents 2025. University terms are available at university level. Topic-specific terms would require a separately defined and validated term calculation. Journey evidence depends on retained source and intermediate records. The journey displays the available evidence for each stage. Some lab exercises are educational examples with references to the related production operation. Alternate prepared inputs are provided for selected operations. The exhaustive browser lab pass covered default inputs. The six member views use the saved defense guide and the academic compliance views retain the existing evidence and outstanding requirements.

### Changed-file inventory

| Change | Paths |
|---|---|
| Updated server and GUI | dashboard.py, gui/app.js, gui/atlas_data.py, gui/evidence-ui.js, gui/evidence.py, gui/index.html, gui/styles.css |
| Added analytics | gui/research.py, gui/research-ui.js |
| Updated tests and guides | tests/test_atlas.py, GUI_README_AR.md, GUI_QA.md |
| Added screenshots | gui_screenshots/atlas2-comparison-1920x1080.png, gui_screenshots/atlas2-network-1366x768.png |

The existing START_DASHBOARD.bat launches this version. The pre-redesign GUI backup is atlas-before-2.zip in the task artifacts folder, alongside the before-change hash manifest atlas-data-before.csv.
