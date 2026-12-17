# Egyptian Research Atlas 3.0

Atlas V3 serves the v0 Next.js export and the verified Python API from one loopback server. The Next.js export includes the IBM Plex fonts. The original verified submission supplies the Python implementation, final datasets, reports, and original PNG figures. V3 uses a compact aggregate projection for fast offline navigation and requests paginated records and selected lineage over the local API.

## Start

From the repository root, complete the Python and Git LFS setup in the [main README](../README.md), then run [START_ATLAS_V3.bat](../START_ATLAS_V3.bat). The launcher uses the root `.venv` environment and serves the app at [http://127.0.0.1:3040/](http://127.0.0.1:3040/). The runtime uses the tracked static files in `out`. Node.js is only needed to rebuild the frontend.

The original standalone packaging launcher and its historical verification references are retained for context; bundled wheels and standalone verification scripts are not tracked in this repository.

## Rebuild after selecting a different verified release

Run these commands from Atlas V3 with a compatible Python environment. Set `ATLAS_SOURCE` before running them if the verified submission is elsewhere.

```powershell
$env:ATLAS_SOURCE = (Resolve-Path ..).Path
../.venv/Scripts/python.exe atlas_v3.py --snapshot
$env:NEXT_TELEMETRY_DISABLED = '1'
node node_modules/next/dist/bin/next build
```

The hash guard compares the final datasets and projection inputs to the saved snapshot before starting the API. The app groups campuses by the saved university classification. It displays citation coverage and omits the prototype’s open-access metric because the final works table lacks that field. Monthly aggregation preserves date precision. The arena shows up to 12 links for the focused institution, and the partner picker provides access to every link within the active filters.

## Historical verification (standalone package)

The following artifacts describe the original V3 packaging and are not included in this Git repository.

- `verification/release_check.py` compares all 72 institution metrics and every projected collaboration edge to the final files, then exercises the live records, lineage and simulator APIs.
- `verification/browser_check.py` exercises Chrome at 1366×768 and 1920×1080, blocks external origins, and captures the active app and a WebGL-disabled fallback.
- `protected-before.csv` and `verification/protected-after.csv` hold SHA-256 inventories of the protected original files.
- [دليل الاستخدام بالعربية](GUIDE_AR.md)

