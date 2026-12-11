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
