# Egyptian Research Atlas 3.0

Atlas V3 serves the v0 Next.js export and the verified Python API from one loopback server. The Next.js export includes the IBM Plex fonts. The original verified submission supplies the Python implementation, final datasets, reports, and original PNG figures. V3 uses a compact aggregate projection for fast offline navigation and requests paginated records and selected lineage over the local API.

## Start

Run `START_ATLAS_V3.bat`. Keep the verified submission alongside V3, or set `ATLAS_SOURCE` to its location. The packaged wheels target 64-bit Windows with Python 3.11. The launcher uses an existing verified Python environment if present and can create a V3-local environment from the bundled wheels. Chrome is used by the browser verification suite.

The default address is [http://127.0.0.1:3040/](http://127.0.0.1:3040/). Use `START_ATLAS_V3.bat --port 3041` if needed. The runtime uses static files in `out`. Node is needed only to rebuild the frontend.

## Rebuild after selecting a different verified release

Run these commands from Atlas V3 with a compatible Python environment. Set `ATLAS_SOURCE` before running them if the verified submission is elsewhere.

```powershell
../Project23_GitHub_Submission/.venv/Scripts/python.exe atlas_v3.py --snapshot
$env:NEXT_TELEMETRY_DISABLED = '1'
node node_modules/next/dist/bin/next build
```

The hash guard compares the final datasets and projection inputs to the saved snapshot before starting the API. The app groups campuses by the saved university classification. It displays citation coverage and omits the prototype’s open-access metric because the final works table lacks that field. Monthly aggregation preserves date precision. The arena shows up to 12 links for the focused institution, and the partner picker provides access to every link within the active filters.

## Verification

- `verification/release_check.py` compares all 72 institution metrics and every projected collaboration edge to the final files, then exercises the live records, lineage and simulator APIs.
- `verification/browser_check.py` exercises Chrome at 1366×768 and 1920×1080, blocks external origins, and captures the active app and a WebGL-disabled fallback.
- `protected-before.csv` and `verification/protected-after.csv` hold SHA-256 inventories of the protected original files.
- [دليل الاستخدام بالعربية](GUIDE_AR.md)

