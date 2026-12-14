"""Egyptian Research Atlas local web server. Run with Python 3.11 or newer."""

import argparse
import csv
import json
import re
import sys
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.dont_write_bytecode = True
from gui.atlas_data import Atlas, SOURCES, search_text
from gui.research import DIMENSIONS, METRICS
from gui.evidence import CATEGORIES, DEMO_LABELS, EXCERPTS, MEMBERS, STATUSES, TABLES

ROOT = Path(__file__).resolve().parent
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/evidence-ui.js": ("evidence-ui.js", "text/javascript; charset=utf-8"),
    "/research-ui.js": ("research-ui.js", "text/javascript; charset=utf-8"),
    "/atlas.svg": ("atlas.svg", "image/svg+xml"),
}
WORK_ID = re.compile(r"W-[0-9a-f]{16}")
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
       "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


def one(params, key, default="", max_length=240):
    values = params.get(key, [default])
    if len(values) != 1 or len(values[0]) > max_length or any(ord(char) < 32 for char in values[0]):
        raise ValueError(f"Invalid {key} parameter.")
    return values[0]


def integer(params, key, default, lower, upper):
    value = one(params, key, str(default), 12)
    if not re.fullmatch(r"-?[0-9]+", value) or not lower <= int(value) <= upper:
        raise ValueError(f"{key} must be an integer between {lower} and {upper}.")
    return int(value)


def choice(params, key, allowed, default=""):
    value = one(params, key, default)
    if value not in allowed:
        raise ValueError(f"Unsupported {key} value.")
    return value


def work_id(params):
    key = one(params, "id")
    if not WORK_ID.fullmatch(key):
        raise ValueError("Enter a complete Work ID, such as W- followed by 16 hexadecimal characters.")
    return key


class AtlasServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, atlas):
        self.atlas = atlas
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(15)
        super().setup()

    def log_message(self, format, *args):
        # Avoid recording publication queries and workstation paths.
        pass

    def send_content(self, status, content, mime):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        self.send_content(status, data, "application/json; charset=utf-8")

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        headers = self.headers.get_all("Host", [])
        if len(headers) != 1 or headers[0].lower() not in hosts or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Use the local dashboard address."})
            return
        try:
            target = urlsplit(self.path)
            if len(self.path) > 4096 or target.netloc or target.scheme or target.fragment:
                raise ValueError("Invalid request address.")
            if target.path.startswith("/api/"):
                params = parse_qs(target.query, keep_blank_values=True, max_num_fields=12, errors="strict")
                result = self.api(target.path, params)
                if result is not None:
                    self.send_json(HTTPStatus.OK, result)
                    return
            if target.path in STATIC:
                name, mime = STATIC[target.path]
                directory = ROOT / "gui"
                path = directory / name
                if path.is_file() and path.resolve().parent == directory.resolve():
                    self.send_content(HTTPStatus.OK, path.read_bytes(), mime)
                    return
            if target.path.startswith("/figures/"):
                figure = self.server.atlas.figure_path(target.path.removeprefix("/figures/"))
                if figure:
                    self.send_content(HTTPStatus.OK, figure.read_bytes(), "image/png")
                    return
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Record or route not found."})
        except (ConnectionError, TimeoutError):
            return
        except ValueError as exc:
            message = str(exc) if type(exc) is ValueError and exc.__cause__ is None else "The request could not be read."
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": message})
        except (OSError, KeyError, csv.Error):
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "A saved release file could not be read."})

    def api(self, path, params):
        atlas = self.server.atlas
        if path == "/api/research-options":
            return {"dimensions": {d: atlas.labels(d) for d in DIMENSIONS}, "examples": atlas.prepared()}
        if path == "/api/compare":
            return atlas.compare(one(params,"ids",max_length=180))
        if path == "/api/network":
            return atlas.network(integer(params,"limit",10,2,20), integer(params,"minimum",1,1,100000),
                                 choice(params,"group",("",*atlas.labels("group"))), choice(params,"focus",("",*atlas.universities)))
        if path in ("/api/analyze","/api/research-records"):
            filters = {d: value for d in DIMENSIONS if (value := choice(params,d,("",*atlas.labels(d))))}
            if path == "/api/research-records":
                dimension = choice(params, "group_dimension", ("", *DIMENSIONS))
                group = (dimension, choice(params, "group_value", tuple(atlas.labels(dimension)))) if dimension else None
                return atlas.research_records(filters,integer(params,"page",1,1,100000),one(params,"pair"),group)
            return atlas.analyze(choice(params,"dimension",DIMENSIONS,"university"),choice(params,"metric",METRICS,"works"),
                                 filters,integer(params,"limit",15,1,72),choice(params,"direction",("desc","asc"),"desc")=="asc")
        if path == "/api/journey":
            return atlas.journey(work_id(params),integer(params,"step",0,0,7))
        if path in {"/api/compliance", "/api/ingestion", "/api/evidence-table"}:
            page = integer(params, "page", 1, 1, 100_000)
            size = integer(params, "size", 20, 1, 50)
            query = one(params, "q")
            if path == "/api/compliance":
                return atlas.compliance(query, choice(params, "category", ("", *CATEGORIES, "Individual discussion", "Cover sheet")),
                                        choice(params, "status", ("", *STATUSES)), choice(params, "member", ("", *MEMBERS)), page, size)
            if path == "/api/ingestion":
                return atlas.ingestion(choice(params, "source", ("", "ror", "wikipedia", "openalex", "crossref", "_runs")), query, page, size)
            return atlas.evidence_table(choice(params, "kind", ("profile", "analytical", *TABLES), "profile"), query,
                                        one(params, "status"), page, size)
        if path == "/api/hash":
            return atlas.verify_hash(one(params, "file"))
        if path == "/api/figures":
            return atlas.official_figures()
        if path == "/api/team":
            return {"guide": atlas.evidence_text("docs/TEAM_MEMBER_DEFENSE_GUIDE_AR.md")}
        if path == "/api/policy":
            return {"policy": atlas.evidence_text("reports/missing_value_policy.md")}
        if path == "/api/demo":
            if not one(params, "key"):
                return {"examples": DEMO_LABELS}
            return atlas.demo(choice(params, "key", DEMO_LABELS), one(params, "input", max_length=1100))
        if path == "/api/excerpt":
            return atlas.excerpt(choice(params, "key", EXCERPTS))
        if path == "/api/locate":
            return atlas.locate(one(params, "q"))
        if path == "/api/overview":
            return atlas.overview()
        if path == "/api/universities":
            return atlas.university_list(search_text(one(params, "q")), one(params, "group"),
                                        choice(params, "sort", ("output", "fewest", "name"), "output"))
        if path == "/api/university":
            return atlas.university(one(params, "id"))
        if path == "/api/publications":
            return atlas.publications(one(params, "q"), one(params, "university"),
                                      choice(params, "source", ("", *SOURCES)),
                                      choice(params, "type", ("", *atlas.types)),
                                      choice(params, "topic", ("", *atlas.topic_counts)),
                                      choice(params, "sort", atlas.order, "recent"),
                                      integer(params, "page", 1, 1, 100_000), integer(params, "size", 20, 1, 50))
        if path == "/api/publication":
            return atlas.publication(work_id(params))
        if path == "/api/quality":
            return atlas.quality()
        if path == "/api/pipeline":
            return atlas.pipeline()
        if path == "/api/sample":
            seed = integer(params, "seed", 23, -2_147_483_648, 2_147_483_647)
            return {"seed": seed, "id": atlas.sample(seed)}
        if path == "/api/trace":
            return atlas.trace(work_id(params))
        if path == "/api/raw":
            return atlas.raw(work_id(params), integer(params, "record", 0, 0, 1_000_000))
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766, help="localhost port (default: 8766)")
    parser.add_argument("--open", action="store_true", help="Open the browser after the index is ready")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    start = time.perf_counter()
    print("Egyptian Research Atlas | Reading the saved release…", flush=True)
    try:
        atlas = Atlas(ROOT)
        server = AtlasServer(args.port, atlas)
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        print(f"Atlas could not start: {exc}", file=sys.stderr)
        return 1
    with server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Ready in {time.perf_counter() - start:.2f}s | {url} | Ctrl+C to stop", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nAtlas stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
