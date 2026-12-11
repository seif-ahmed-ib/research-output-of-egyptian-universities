"""Raw snapshots, manifest and the ROR registry file (Member 1)."""
import gzip
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from .common import REJECT_COLUMNS, as_json, read_rows, utc_now, write_csv
from .logging_utils import get_logger

MANIFEST_COLUMNS = ["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]
ORG_COLUMNS = [
    "ror_id", "name_ar", "name_en", "aliases", "acronyms", "former_names", "country_code",
    "organization_type", "status", "established", "relationships", "raw_ref",
]
REVIEW_COLUMNS = ["ror_id", "name_en", "organization_type", "status", "selected", "reason", "raw_ref"]


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def stamp() -> str:
    return utc_now().replace("-", "").replace(":", "")


# ---------------------------------------------------------------- manifest
def manifest_path(root):
    return Path(root) / "data" / "raw" / "MANIFEST.csv"


def read_manifest(root):
    path = manifest_path(root)
    return read_rows(path) if path.exists() else []


def save_snapshot(root, relative, content: bytes, source_url, rows, notes="", compress=False, retrieved_at=None):
    """Write a new raw file exactly once and record it in the manifest.

    compress=True stores the response bytes losslessly with gzip (fixed mtime).
    """
    root = Path(root)
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(content, mtime=0) if compress else content
    with open(path, "xb") as handle:  # "x": raw files are never overwritten
        handle.write(data)
    entry = {
        "file": Path(relative).as_posix(), "source_url": source_url, "retrieved_at_utc": retrieved_at or utc_now(),
        "sha256": hashlib.sha256(data).hexdigest(), "rows": rows, "notes": notes,
    }
    write_csv(manifest_path(root), read_manifest(root) + [entry], MANIFEST_COLUMNS)
    return entry["file"]


def verify_manifest(root):
    """Return a list of problems; an empty list means every raw file matches its hash."""
    root = Path(root).resolve()
    entries = read_manifest(root)
    problems = [] if entries else ["MANIFEST.csv is missing or empty"]
    listed = set()
    for entry in entries:
        name = entry["file"]
        path = (root / name).resolve()
        if name in listed:
            problems.append(f"{name}: listed twice")
        listed.add(name)
        if root / "data" / "raw" not in path.parents:
            problems.append(f"{name}: path is outside data/raw")
        elif not path.is_file():
            problems.append(f"{name}: file is missing")
        elif sha256_file(path) != entry["sha256"]:
            problems.append(f"{name}: SHA-256 mismatch")
    for path in (root / "data" / "raw").rglob("*"):
        relative = path.relative_to(root).as_posix()
        if path.is_file() and path.name not in {"MANIFEST.csv", ".gitkeep"} and relative not in listed:
            problems.append(f"{relative}: raw file not listed in manifest")
    return problems


def read_raw_json(root, relative):
    path = Path(root) / relative
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    return json.loads(data.decode("utf-8"))


# ---------------------------------------------------------------- run records
def save_run_record(root, source, record):
    """Immutable description of one collection run (which files, which scope, complete or not)."""
    record = dict(record, source=source, finished_at_utc=utc_now())
    name = f"data/raw/_runs/{source}__{stamp()}.json"
    suffix = 1
    while (Path(root) / name).exists():
        suffix += 1
        name = f"data/raw/_runs/{source}__{stamp()}_{suffix}.json"
    save_snapshot(root, name, as_json(record).encode("utf-8"), record.get("source_url", ""), len(record["files"]),
                  f"{source} collection run: {record['status']}")


def latest_run(root, source):
    """The newest complete run of a source; if none is complete, the newest run."""
    runs = []
    for entry in read_manifest(root):
        if entry["file"].startswith(f"data/raw/_runs/{source}__"):
            runs.append(read_raw_json(root, entry["file"]))
    if not runs:
        raise FileNotFoundError(f"No collected raw data for '{source}'. Run: python -m src.pipeline collect")
    complete = [run for run in runs if run["status"] == "complete"]
    return (complete or runs)[-1]


# ---------------------------------------------------------------- ROR
def collect_ror(ctx, client):
    """Download the newest ROR data dump from Zenodo (skipped when a local copy is configured)."""
    local = ctx.config["sources"].get("ror_local_file")
    if local:
        content = Path(local).read_bytes()
        url, name = "https://doi.org/10.5281/zenodo.6347574", Path(local).name
    else:
        record = client.get_json(ctx.config["sources"]["ror_record_url"])
        archive = next(item for item in record["files"] if item["key"].endswith(".zip"))
        url = archive["links"].get("self") or archive["links"]["content"]
        name = archive["key"]
        content = client.get(url).content
    organizations = load_ror_json(content)
    target = f"data/raw/ror/{Path(name).stem}__{stamp()}.zip"
    save_snapshot(ctx.root, target, content, url, len(organizations), f"ROR data dump {name}")
    save_run_record(ctx.root, "ror", {"status": "complete", "files": [target], "source_url": url, "release": name})


def load_ror_json(content: bytes):
    """Return the organization list from a ROR dump zip."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [n for n in archive.namelist() if n.endswith(".json")]
        # Old dumps hold two JSON files; the schema v2 file is the one to read.
        preferred = [n for n in names if "schema_v2" in n] or names
        if not preferred:
            raise ValueError("ROR zip holds no JSON file")
        return json.loads(archive.read(sorted(preferred)[0]).decode("utf-8"))


def ror_names(organization, wanted_type):
    return [n["value"] for n in organization.get("names", []) if wanted_type in n.get("types", [])]


def ror_country(organization):
    for location in organization.get("locations", []):
        code = location.get("geonames_details", {}).get("country_code")
        if code:
            return code
    return ""


def organization_row(organization, raw_file):
    names = organization.get("names", [])
    display = ror_names(organization, "ror_display")
    english = [n["value"] for n in names if n.get("lang") == "en" and "acronym" not in n.get("types", [])]
    arabic = [n["value"] for n in names
              if (n.get("lang") == "ar" or re.search("[؀-ۿ]", n["value"])) and "acronym" not in n.get("types", [])]
    primary = (display or english or [n["value"] for n in names] or [""])[0]
    if re.search("[؀-ۿ]", primary) and english:
        primary = english[0]
    others = sorted({n["value"] for n in names if "acronym" not in n.get("types", [])} - {primary})
    relationships = [{"type": r.get("type"), "id": r.get("id"), "label": r.get("label")}
                     for r in organization.get("relationships", [])]
    return {
        "ror_id": organization["id"],
        "name_ar": arabic[0] if arabic else None,
        "name_en": primary,
        "aliases": others,
        "acronyms": ror_names(organization, "acronym"),
        "former_names": [r["label"] for r in relationships if r["type"] == "predecessor"],
        "country_code": ror_country(organization),
        "organization_type": organization.get("types", []),
        "status": organization.get("status", ""),
        "established": organization.get("established"),
        "relationships": relationships,
        "raw_ref": f"{raw_file}#ror:{organization['id']}",
    }


def university_decision(row, settings):
    """Documented rule that decides whether an Egyptian organization is a university."""
    if row["ror_id"] in settings["exclude_ror_ids"]:
        return False, "excluded by reviewer in config"
    if row["ror_id"] in settings["include_ror_ids"]:
        return True, "included by reviewer in config"
    if row["status"] != "active":
        return False, "not active"
    if "education" not in row["organization_type"]:
        return False, "type is not education"
    names = " ".join([row["name_en"], row["name_ar"] or "", *row["aliases"]]).lower()
    if not any(word in names for word in settings["name_keywords"]):
        return False, "education organization without 'university' in any name (review)"
    return True, "active education organization named as a university"


def import_existing(root, ror_zip, ror_url, ror_retrieved, wiki_html, wiki_retrieved):
    """Register ROR and Wikipedia files that were already downloaded (no network)."""
    from .scraping import parse_universities
    content = Path(ror_zip).read_bytes()
    target = f"data/raw/ror/{Path(ror_zip).name}"
    save_snapshot(root, target, content, ror_url, len(load_ror_json(content)),
                  "ROR data dump imported from an earlier download; retrieved_at_utc is the recorded estimate",
                  retrieved_at=ror_retrieved)
    save_run_record(root, "ror", {"status": "complete", "files": [target], "source_url": ror_url, "release": Path(ror_zip).name})
    html = Path(wiki_html).read_bytes()
    url = "https://en.wikipedia.org/wiki/List_of_universities_in_Egypt"
    target = f"data/raw/wikipedia/{Path(wiki_html).name}"
    save_snapshot(root, target, html, url, len(parse_universities(html, target, url)),
                  "rows = universities parsed from the page", retrieved_at=wiki_retrieved)
    save_run_record(root, "wikipedia", {"status": "complete", "files": [target], "source_url": url})


def parse_ror(ctx):
    """Stage: ROR dump -> Egyptian organizations, university list and a country lookup."""
    run = latest_run(ctx.root, "ror")
    raw_file = run["files"][0]
    organizations = load_ror_json((ctx.root / raw_file).read_bytes())
    countries = {o["id"]: ror_country(o) for o in organizations}
    egyptian = sorted((organization_row(o, raw_file) for o in organizations if ror_country(o) == "EG"),
                      key=lambda row: row["ror_id"])
    universities, review = [], []
    for row in egyptian:
        selected, reason = university_decision(row, ctx.config["universities"])
        review.append(dict(row, selected="yes" if selected else "no", reason=reason))
        if selected:
            universities.append(row)
    if not universities:
        raise ValueError("No Egyptian universities found in the ROR dump")
    write_csv(ctx.interim("ror_egyptian_organizations.csv"), egyptian, ORG_COLUMNS)
    write_csv(ctx.interim("ror_universities.csv"), universities, ORG_COLUMNS)
    write_csv(ctx.interim("ror_university_review.csv"), review, REVIEW_COLUMNS)
    write_csv(ctx.rejected("rejected_ror_organizations.csv"),
              [{"source": "ror", "record_id": r["ror_id"], "raw_ref": r["raw_ref"], "step": "university_scope",
                "reject_reason": r["reason"]} for r in review if r["selected"] == "no"], REJECT_COLUMNS)
    write_csv(ctx.interim("ror_countries.csv"),
              [{"ror_id": k, "country_code": v} for k, v in sorted(countries.items())], ["ror_id", "country_code"])
    get_logger().info("parse_ror total=%d egyptian=%d universities=%d", len(organizations), len(egyptian), len(universities))
