"""Read-only Atlas V3 bridge over the verified Python release."""
import argparse
import calendar
import hashlib
import json
import mimetypes
import os
import sys
import webbrowser
from collections import Counter
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("ATLAS_SOURCE", HERE.parent)).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from dashboard import Handler, choice
from gui.atlas_data import Atlas, rows


def input_hashes(root):
    files = list((root / "data/final").glob("*.csv"))
    files.extend(root / path for path in (
        "data/raw/MANIFEST.csv", "reports/validation_report.md",
        "reports/row_count_reconciliation.csv", "reports/cleaning_changelog.csv",
    ))
    result = {}
    for path in sorted(files):
        with path.open("rb") as stream:
            result[path.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def snapshot(atlas):
    overview = atlas.overview()
    sources = atlas.sources
    manifest = Counter(Path(f).parts[2] for f in atlas.manifest if len(Path(f).parts) > 3)
    dates = Counter()
    undated = Counter()
    for work in atlas.works.values():
        value = work["publication_date"]
        if work["date_precision"] in {"day", "month"} and len(value) >= 7:
            dates[value[:7]] += 1
        else:
            undated[work["date_precision"] or "missing"] += 1
    months = [
        {"month": calendar.month_abbr[month] if len(overview["years"]) == 1 else f"{calendar.month_abbr[month]} {year}",
         "value": dates[f"{year}-{month:02d}"]}
        for year in overview["years"] for month in range(1, 13)
    ]
    if sum(row["value"] for row in months) + sum(undated.values()) != len(atlas.works):
        raise ValueError("Monthly date coverage does not reconcile to the release.")
    universities = []
    for row in atlas.university_list():
        key = row["university_id"]
        metrics = atlas.metrics(atlas.university_works.get(key, set()))
        detail = atlas.university(key)
        universities.append({
            "id": key, "name": row["name_en"], "nameAr": row["name_ar"],
            "short": row["name_en"], "classification": row["university_group"],
            "publications": row["works"], "internationalShare": metrics["percent"] / 100 if metrics["percent"] is not None else None,
            "citationsPerPaper": metrics["citations"] / metrics["measured"] if metrics["measured"] else None,
            "measuredCitations": metrics["measured"],
            "topTopics": [item["label"] for item in detail["topics"][:6]],
            "topicCounts": {item["label"]: item["value"] for item in detail["topics"]},
        })
    network = atlas.network(len(universities), 1, "", "")
    pipeline = atlas.pipeline()
    tables = {}
    for row in pipeline["dictionary"]:
        tables.setdefault(row["table_name"], []).append(row)
    datasets = [
        {"name": file.name, "description": f"{len(tables.get(file.stem, []))} documented fields", "rows": sum(1 for _ in rows(file)), "provenance": "verified"}
        for file in sorted(atlas.final.glob("*.csv"))
    ]
    summary = {
        "uniquePublications": overview["works"], "universities": overview["university_count"],
        "workUniversityLinks": overview["links"], "internationalPublications": overview["international"],
        "internationalPartners": overview["partner_count"], "rawFiles": overview["raw_files"],
        "validationChecksPassed": overview["validation"]["passed"], "finalDatasets": overview["datasets"],
        "researchPeriod": "–".join(map(str, dict.fromkeys((overview["years"][0], overview["years"][-1])))),
        "sourceIntegration": {"openAlexOnly": sources["openalex_only"], "both": sources["both"], "crossrefOnly": sources["crossref_only"]},
    }
    return {
        "summary": summary, "universities": universities, "months": months, "undated": dict(undated),
        "partners": overview["charts"]["countries"][:12], "topics": overview["charts"]["topics"],
        "edges": [{"source": row["a"], "target": row["b"], "shared": row["count"]} for row in network["edges"]],
        "checks": atlas.validation, "datasets": datasets,
        "rawFiles": [{"source": name, "files": count} for name, count in sorted(manifest.items())],
        "reconciliation": pipeline["reconciliation"], "changes": pipeline["changelog"][:5],
        "unmatchedAffiliations": pipeline["affiliations"], "figures": atlas.official_figures(),
        "examples": atlas.prepared(), "inputHashes": input_hashes(atlas.root),
    }


class V3Handler(Handler):
    def api(self, path, params):
        if path == "/api/v3/health":
            return {"status": "ready"}
        return super().api(path, params)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith(("/api/", "/figures/")):
            return super().do_GET()
        if self.headers.get_all("Host") not in ([f"127.0.0.1:{self.server.server_port}"], [f"localhost:{self.server.server_port}"]):
            self.send_error(403)
            return
        directory = (HERE / "out").resolve()
        file = (directory / path.strip("/")).resolve()
        if not file.is_relative_to(directory):
            self.send_error(404)
            return
        if file.is_dir():
            file = file / "index.html"
        if not file.is_file():
            self.send_error(404)
            return
        try:
            payload = file.read_bytes()
            mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
        except (ConnectionError, TimeoutError):
            return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=3040, type=int)
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.snapshot and not (HERE / "out/index.html").exists():
        parser.error("The offline frontend is missing. Build the export first.")
    if not args.snapshot:
        built = json.loads((HERE / "lib/data/release.json").read_text(encoding="utf-8"))
        if built["inputHashes"] != input_hashes(ROOT):
            parser.error("The saved release differs from the frontend snapshot. Regenerate the snapshot and rebuild the offline export.")
    atlas = Atlas(ROOT)
    if args.snapshot:
        data = snapshot(atlas)
        (HERE / "lib/data/release.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(json.dumps(data["summary"], ensure_ascii=False))
        print("Month coverage:", sum(x["value"] for x in data["months"]), "Unallocated:", data["undated"])
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), V3Handler) as server:
        server.atlas = atlas
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Atlas V3: {url}", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()


