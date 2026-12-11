"""SYNTHETIC raw snapshots for tests and a dry run (Member 6). Never research data."""
import io
import json
import shutil
import zipfile
from pathlib import Path

from .files import save_run_record, save_snapshot

NAMES = [  # ror suffix, English, Arabic, acronym, group, founded
    ("0aaaaaa01", "Cairo University", "جامعة القاهرة", "CU", "Public", 1908),
    ("0aaaaaa02", "Helwan University", "جامعة حلوان", "HU", "Public", 1975),
    ("0aaaaaa03", "Ain Shams University", "جامعة عين شمس", "ASU", "Public", 1950),
    ("0aaaaaa04", "Alexandria University", "جامعة الإسكندرية", "ALEXU", "Public", 1938),
    ("0aaaaaa05", "Mansoura University", "جامعة المنصورة", "MU", "Public", 1972),
    ("0aaaaaa06", "Alexandria National University", None, "ANU", "National", 2021),
    ("0aaaaaa07", "German University in Cairo", None, "GUC", "Private", 2002),
]
ROR = "https://ror.org/"


def organization(suffix, name, arabic, acronym, founded, country="EG", kind="education"):
    names = [{"value": name, "types": ["ror_display", "label"], "lang": "en"},
             {"value": acronym, "types": ["acronym"], "lang": None}]
    if arabic:
        names.append({"value": arabic, "types": ["label"], "lang": "ar"})
    return {"id": ROR + suffix, "status": "active", "types": [kind], "names": names, "established": founded,
            "locations": [{"geonames_details": {"country_code": country}}], "relationships": []}


def institution(suffix, name, country="EG"):
    return {"id": "https://openalex.org/I" + suffix[-3:], "display_name": name, "ror": ROR + suffix,
            "country_code": country}


def openalex_work(number, doi, year, affiliations, citations=3, kind="article", abstract=True):
    return {
        "id": f"https://openalex.org/W{number}", "doi": f"https://doi.org/{doi.upper()}" if doi else None,
        "title": f"Synthetic <i>clinical</i> study number {number}", "publication_date": f"{year}-03-0{number % 9 + 1}",
        "type": kind, "cited_by_count": citations,
        "authorships": [{"author": {"display_name": f"Author {i}"}, "countries": [inst["country_code"]],
                         "institutions": [inst]} for i, inst in enumerate(affiliations)],
        "abstract_inverted_index": {"Egyptian": [0], "water": [1], "pollution": [2], "patients": [3]} if abstract else None,
        "topics": [{"display_name": "Synthetic topic"}], "primary_location": {"source": None},
    }


def crossref_work(doi, parts, ror=None, funder_only=False):
    affiliation = [] if funder_only or not ror else [{"name": "Synthetic affiliation", "id": [{"id": ROR + ror, "id-type": "ROR"}]}]
    return {"DOI": doi, "title": ["Synthetic Crossref record"], "type": "journal-article", "publisher": "Synthetic Press",
            "published": {"date-parts": [parts]}, "is-referenced-by-count": 2,
            "author": [{"given": "A", "family": "B", "affiliation": affiliation}]}


def write_demo_config(source, target):
    """The synthetic works are dated 2023-2025, whatever study window the real config.yaml uses."""
    import re
    text = Path(source).read_text(encoding="utf-8")
    text = re.sub(r"(?m)^(\s*start_year:\s*)\d+", r"\g<1>2023", text)
    text = re.sub(r"(?m)^(\s*end_year:\s*)\d+", r"\g<1>2025", text)
    Path(target).write_text(text, encoding="utf-8")


def build_demo(code_root, root):
    """Create demo_run/ (or another root) with config, README template and synthetic raw files."""
    if root.resolve() == code_root.resolve():
        raise ValueError("demo data cannot be written into the project root")
    shutil.rmtree(root, ignore_errors=True)
    (root / "docs").mkdir(parents=True)
    for relative in ("config.yaml", "manual_matches.csv", "docs/readme_template.md"):
        if (code_root / relative).exists():
            shutil.copyfile(code_root / relative, root / relative)
    write_demo_config(code_root / "config.yaml", root / "config.yaml")

    organizations = [organization(s, n, a, c, f) for s, n, a, c, _, f in NAMES]
    organizations.append(organization("0aaaaaa08", "Synthetic Research Centre", None, "SRC", 1990, kind="facility"))
    organizations.append(organization("0bbbbbb01", "Synthetic Foreign University", None, "SFU", 1900, country="SA"))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo("v0-synthetic-ror-data.json", date_time=(2026, 1, 1, 0, 0, 0))
        archive.writestr(info, json.dumps(organizations, ensure_ascii=False))
    add(root, "ror", "data/raw/ror/synthetic.zip", buffer.getvalue(), len(organizations))

    sections = ""
    for group in ("Public", "National", "Private"):
        rows = "".join(f"<tr><td><a href='/wiki/x'>{n}</a>[1]</td><td>{c}</td><td>{f}</td></tr>"
                       for _, n, _, c, g, f in NAMES if g == group)
        if group == "Public":
            rows += "<tr><td>Unknown Test University of Nowhere</td><td></td><td></td></tr>"
        sections += (f"<div class='mw-heading mw-heading2'><h2>{group} universities</h2></div><table class='wikitable'>"
                     f"<tr><th>University</th><th>Common abbreviation</th><th>Year established</th></tr>{rows}</table>")
    html = f"<html><body><div class='mw-parser-output'>{sections}</div></body></html>".encode("utf-8")
    add(root, "wikipedia", "data/raw/wikipedia/synthetic.html", html, len(NAMES) + 1)

    cu, helwan = institution("0aaaaaa01", "Cairo University"), institution("0aaaaaa02", "Helwan University")
    foreign = institution("0bbbbbb01", "Synthetic Foreign University", "SA")
    works = [
        openalex_work(1, "10.1234/one", 2023, [cu, cu, helwan, foreign]),
        openalex_work(2, "10.1234/two", 2024, [cu, foreign]),
        openalex_work(3, "10.1234/two", 2024, [helwan], abstract=False),          # duplicate DOI
        openalex_work(4, None, 2025, [institution("0aaaaaa08", "Synthetic Research Centre"), cu], citations=0),
        openalex_work(5, "10.1234/five", 2025, [institution("0aaaaaa06", "Alexandria National University")]),
        openalex_work(6, "10.1234/six", 2024, [institution("0aaaaaa07", "German University in Cairo")], kind="paratext"),
        openalex_work(7, "10.1234/old", 1990, [cu]),                              # outside the window
        openalex_work(8, "10.1234/eight", 2023, [institution("0aaaaaa03", "Ain Shams University")]),
        openalex_work(9, "10.1234/nine", 2024, [institution("0aaaaaa04", "Alexandria University")]),
        openalex_work(10, "10.1234/ten", 2025, [institution("0aaaaaa05", "Mansoura University")]),
    ]
    page = json.dumps({"meta": {"count": len(works), "next_cursor": None}, "results": works}).encode("utf-8")
    add(root, "openalex", "data/raw/openalex/synthetic.json.gz", page, len(works), compress=True)
    items = [crossref_work("10.1234/ONE", [2023, 3]), crossref_work("10.1234/cr-only", [2024], "0aaaaaa02"),
             crossref_work("10.1234/funder", [2024, 1, 1], funder_only=True)]
    page = json.dumps({"message": {"total-results": len(items), "items": items}}).encode("utf-8")
    add(root, "crossref", "data/raw/crossref/synthetic.json.gz", page, len(items), compress=True,
        independent_files=["data/raw/crossref/synthetic.json.gz"])


def add(root, source, relative, content, rows, compress=False, **extra):
    save_snapshot(root, relative, content, "synthetic://not-a-real-source", rows, "SYNTHETIC", compress=compress)
    save_run_record(root, source, {"status": "complete", "synthetic": True, "files": [relative],
                                   "years": [2023, 2024, 2025], "source_url": "synthetic://not-a-real-source", **extra})
