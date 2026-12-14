"""Read-only access to the research release and its audit files."""

import csv
import json
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from threading import Lock

from src.integration import PRIORITY
from src.provenance import RawReader
from .evidence import Evidence
from .research import Research


FIGURES = {
    "01.png": "Research output by university",
    "02.png": "Leading international partners",
    "03.png": "Output by university group",
    "04.png": "Missing values before and after cleaning",
    "05.png": "OpenAlex citations before and after cleaning",
    "06.png": "OpenAlex–Crossref DOI integration",
    "quality_years.png": "Publication-year coverage",
}
ARABIC_CHARS = str.maketrans("أإآٱىةؤئ", "اااايهوي", "ـ")
ARABIC_MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
RAW_PATH = re.compile(r"data/raw/(openalex|crossref)/[\w.-]+\.json(?:\.gz)?", re.ASCII)
RAW_LOCATOR = re.compile(r"(?:/[\w-]+)*/[0-9]+", re.ASCII)
MISSING_CELLS = {"", "[]", "{}"}
SOURCES = {"openalex_only": "OpenAlex only", "both": "Both sources", "crossref_only": "Crossref only"}


def search_text(value):
    value = unicodedata.normalize("NFKC", value).casefold().translate(ARABIC_CHARS)
    return " ".join(ARABIC_MARKS.sub("", value).split())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def decoded_lines(handle):
    # csv.reader joins quoted physical lines. Binary offsets still point to the
    # beginning of each logical row, even with multiline values or UTF-8 text.
    for line in iter(handle.readline, b""):
        yield line.decode("utf-8-sig" if handle.tell() == len(line) else "utf-8")


def scan(path):
    with path.open("rb") as handle:
        reader = csv.reader(decoded_lines(handle))
        headers = next(reader)
        offset = handle.tell()
        for values in reader:
            yield offset, dict(zip(headers, values, strict=True))
            offset = handle.tell()


def read_at(path, offsets):
    with path.open("rb") as handle:
        headers = next(csv.reader(decoded_lines(handle)))
        for offset in offsets:
            handle.seek(offset)
            yield dict(zip(headers, next(csv.reader(decoded_lines(handle))), strict=True))


def relationships(path, key, value):
    links = defaultdict(set)
    for row in rows(path):
        links[row[key]].add(row[value])
    return dict(links)


def ranking(counts):
    return [{"label": name, "value": count} for name, count in
            sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def link_counts(links):
    return Counter(value for values in links.values() for value in values)


class Atlas(Evidence, Research):
    def __init__(self, root):
        self.root = root
        self.final = root / "data/final"
        self.reports = root / "reports"
        self.works_path = self.final / "works.csv"
        self.lineage_path = self.final / "row_lineage.csv"
        self.changes_path = self.reports / "row_change_log.csv"
        self.raw_root = (root / "data/raw").resolve()
        manifest = self.optional_rows("data/raw/MANIFEST.csv")
        self.manifest = {row["file"] for row in manifest or []}
        self.manifest_available = manifest is not None
        self.figures = [{"name": name, "title": title, "url": f"/figures/{name}"}
                        for name, title in FIGURES.items() if self.figure_path(name)]
        self.trace_indexes = None
        self.trace_lock = Lock()

        csv.field_size_limit(max(csv.field_size_limit(), min(sys.maxsize, 16 * 1024 * 1024)))
        self.works = {}
        self.offsets = {}
        self.search_titles = {}
        self.dois = {}
        self.missing = Counter()
        citations = Counter()
        for offset, row in scan(self.works_path):
            key = row["work_id"]
            self.offsets[key] = offset
            self.missing.update(field for field, value in row.items() if value.strip() in MISSING_CELLS)
            self.search_titles[key] = search_text(row["title"])
            if row["doi"]:
                self.dois[row["doi"].casefold()] = key
            work = {field: value for field, value in row.items()
                    if field not in {"abstract", "source_refs", "field_sources", "topics"}}
            count = int(row["citation_count"]) if row["citation_count"] else None
            work["citation_count"] = count
            citations[count] += 1
            self.works[key] = work
        self.order = {
            "recent": sorted(self.works, key=lambda key: self.works[key]["publication_date"], reverse=True),
            "oldest": sorted(self.works, key=lambda key: self.works[key]["publication_date"]),
            "cited": sorted(self.works, key=lambda key: (self.works[key]["citation_count"] is not None,
                          self.works[key]["citation_count"]), reverse=True),
            "title": sorted(self.works, key=self.search_titles.get),
        }

        self.university_links = relationships(self.final / "work_university.csv", "work_id", "university_id")
        self.university_works = defaultdict(set)
        for work, universities in self.university_links.items():
            for university in universities:
                self.university_works[university].add(work)
        self.countries = relationships(self.final / "work_country.csv", "work_id", "country_code")
        self.topics = relationships(self.final / "work_topic.csv", "work_id", "topic")
        self.universities = {}
        for row in rows(self.final / "universities.csv"):
            key = row["university_id"]
            row.pop("raw_ref")
            self.universities[key] = dict(row, works=len(self.university_works.get(key, ())))
        self.terms = defaultdict(list)
        for row in rows(self.final / "university_top_terms.csv"):
            self.terms[row["university_id"]].append({"label": row["term"], "value": int(row["frequency"])})

        group_counts = Counter({row["university_group"]: 0 for row in self.universities.values()})
        for university_ids in self.university_links.values():
            group_counts.update({self.universities[key]["university_group"] for key in university_ids})
        self.sources = Counter(row["source_presence"] for row in self.works.values())
        self.types = sorted({row["work_type"] for row in self.works.values()})
        self.topic_counts = link_counts(self.topics)
        self.years = sorted({int(row["publication_year"]) for row in self.works.values() if row["publication_year"]})
        bins = [("0", 0, 0), ("1–4", 1, 4), ("5–9", 5, 9), ("10–24", 10, 24),
                ("25–99", 25, 99), ("100+", 100, float("inf"))]
        citation_rows = [{"label": label, "value": sum(n for value, n in citations.items()
                          if value is not None and low <= value <= high)} for label, low, high in bins]
        citation_rows.append({"label": "Unavailable", "value": citations[None]})
        # Include complete heavy fields even if they were excluded from the search index.
        with self.works_path.open(encoding="utf-8-sig", newline="") as handle:
            missing_counts = {field: self.missing[field] for field in next(csv.reader(handle))}
        self.charts = {"groups": ranking(group_counts), "countries": ranking(link_counts(self.countries)),
                       "topics": ranking(self.topic_counts), "citations": citation_rows,
                       "missing": ranking(missing_counts),
                       "sources": [{"label": label, "value": self.sources[key], "key": key}
                                   for key, label in SOURCES.items()]}

        self.validation = self.validation_checks()
        self.matches = self.optional_rows("data/interim/university_matching.csv")
        self.reconciliation = self.optional_rows("reports/row_count_reconciliation.csv")

    def optional_rows(self, relative):
        path = self.root / relative
        return list(rows(path)) if path.is_file() else None

    def figure_path(self, name):
        if name not in FIGURES:
            return None
        directory = self.reports / "figures"
        path = directory / name
        return path if path.is_file() and path.resolve().parent == directory.resolve() else None

    def validation_checks(self):
        path = self.reports / "validation_report.md"
        if not path.is_file():
            return None
        checks = []
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.startswith("|"):
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|", 4)]
            if len(cells) == 5 and cells[1] in {"yes", "no"} and cells[2].isdigit():
                name, status, count, severity, rule = cells
                checks.append(dict(name=name, passed=status == "yes", failing_rows=int(count),
                                   severity=severity, rule=rule))
        return checks or None

    def validation_summary(self):
        if self.validation is None:
            return None
        return {"total": len(self.validation), "passed": sum(row["passed"] for row in self.validation),
                "critical_failures": sum(not row["passed"] and row["severity"] == "critical"
                                         for row in self.validation)}

    def overview(self):
        return dict(works=len(self.works), university_count=len(self.universities), years=self.years,
                    links=sum(map(len, self.university_links.values())), international=len(self.countries),
                    partner_count=len(self.charts["countries"]),
                    raw_files=len(self.manifest) if self.manifest_available else None,
                    datasets=len(list(self.final.glob("*.csv"))), figures=self.figures,
                    leaders=self.university_list()[:12], charts=self.charts, validation=self.validation_summary(),
                    matching_review=sum(row["status"] == "needs_review" for row in self.matches)
                    if self.matches is not None else None,
                    filters={"sources": SOURCES, "types": self.types, "topics": sorted(self.topic_counts),
                             "groups": sorted(row["label"] for row in self.charts["groups"])})

    def university_list(self, query="", group="", sort="output"):
        matches = [row for row in self.universities.values() if (not group or row["university_group"] == group)
                   and (not query or any(query in search_text(row[field]) for field in ("name_ar", "name_en", "ror_id")))]
        return sorted(matches, key=lambda row: (row["works"] if sort == "fewest" else -row["works"]
                      if sort == "output" else 0, row["name_en"].casefold(), row["university_id"]))

    def university(self, key):
        if key not in self.universities:
            return None
        work_ids = self.university_works.get(key, ())
        countries = Counter(value for work in work_ids for value in self.countries.get(work, ()))
        topics = Counter(value for work in work_ids for value in self.topics.get(work, ()))
        international = sum(work in self.countries for work in work_ids)
        return dict(self.universities[key], terms=self.terms[key], countries=ranking(countries),
                    topics=ranking(topics), international=international)

    def publications(self, query, university, source, kind, topic, sort, page, size):
        eligible = self.university_works.get(university, set()) if university else None
        query = search_text(query)
        query = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", query)
        matches = []
        for key in self.order[sort]:
            row = self.works[key]
            if eligible is not None and key not in eligible:
                continue
            if source and row["source_presence"] != source or kind and row["work_type"] != kind:
                continue
            if topic and topic not in self.topics.get(key, ()):
                continue
            if query and not (query in self.search_titles[key] or query in row["doi"].casefold()
                              or query in key.casefold()):
                continue
            matches.append(key)
        pages = max(1, (len(matches) + size - 1) // size)
        page = min(page, pages)
        return dict(total=len(matches), page=page, pages=pages, size=size,
                    items=[dict(self.works[key], university_count=len(self.university_links.get(key, ())))
                           for key in matches[(page - 1) * size:page * size]])

    def publication(self, key):
        if key not in self.works:
            return None
        row = next(read_at(self.works_path, [self.offsets[key]]))
        universities = sorted(self.university_links.get(key, ()), key=lambda u: self.universities[u]["name_en"])
        return dict(self.works[key], abstract=row["abstract"], topics=json.loads(row["topics"] or "[]"),
                    source_refs=json.loads(row["source_refs"] or "[]"),
                    field_sources=json.loads(row["field_sources"] or "{}"),
                    universities=[self.universities[u] for u in universities],
                    countries=sorted(self.countries.get(key, ())), keyword_topics=sorted(self.topics.get(key, ())))

    def quality(self):
        rejected = []
        reject_dir = self.root / "data/rejected"
        for filename in ("rejected_ror_organizations.csv", "rejected_universities.csv", "rejected_works.csv",
                         "rejected_integrated_works.csv"):
            records = self.optional_rows(f"data/rejected/{filename}")
            reasons = Counter(row["reject_reason"].partition(";")[0] for row in records or [])
            rejected.append(dict(file=filename, total=len(records) if records is not None else None,
                                 reasons=ranking(reasons)))
        return dict(checks=self.validation, summary=self.validation_summary(),
                    matching=dict(Counter(row["status"] for row in self.matches)) if self.matches is not None else None,
                    unresolved=[row for row in self.matches or [] if row["status"] != "accepted"],
                    missing=self.charts["missing"], rejected=rejected if reject_dir.is_dir() else None)

    def pipeline(self):
        return dict(reconciliation=self.reconciliation, dictionary=self.optional_rows("data/final/data_dictionary.csv"),
                    changelog=self.optional_rows("reports/cleaning_changelog.csv"),
                    affiliations=sum(1 for _ in rows(self.root / "data/interim/unmatched_affiliations.csv"))
                    if (self.root / "data/interim/unmatched_affiliations.csv").is_file() else None)

    def sample(self, seed):
        return random.Random(seed).choice(list(self.works)) if self.works else None

    def locate(self, value):
        value = value.strip()
        canonical = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value.casefold())
        key = "W-" + canonical[2:] if canonical.startswith("w-") else self.dois.get(canonical)
        return {"id": key} if key in self.works else None

    def trace(self, key):
        publication = self.publication(key)
        if publication is None:
            return None
        if not self.lineage_path.is_file():
            return dict(publication=publication, records=[], status="Lineage table unavailable.")
        with self.trace_lock:
            if self.trace_indexes is None:
                lineage = defaultdict(list)
                for offset, row in scan(self.lineage_path):
                    if row["table_name"] == "works":
                        lineage[row["row_key"]].append(offset)
                changes = {row["change_id"]: offset for offset, row in scan(self.changes_path)} \
                    if self.changes_path.is_file() else {}
                self.trace_indexes = lineage, changes
        lineage, changes = self.trace_indexes
        records = []
        for row in read_at(self.lineage_path, lineage.get(key, ())):
            ids = json.loads(row["change_ids"] or "[]")
            row["field_names"] = json.loads(row["field_names"] or "[]")
            row["changes"] = list(read_at(self.changes_path, [changes[c] for c in ids if c in changes])) \
                if self.changes_path.is_file() else []
            row["unavailable_changes"] = [change for change in ids if change not in changes]
            records.append(row)
        return dict(publication=publication, records=records,
                    status="" if records else "No lineage rows were found for this work.",
                    change_log_available=self.changes_path.is_file(), field_precedence=PRIORITY)

    def raw(self, key, index):
        trace = self.trace(key)
        if trace is None or index >= len(trace["records"]):
            return None
        row = trace["records"][index]
        reference = row["raw_ref"]
        file, separator, locator = reference.partition("#")
        match = RAW_PATH.fullmatch(file)
        safe_path = (self.root / file).resolve() if match else None
        if not (separator and match and match[1] == row["source"] and RAW_LOCATOR.fullmatch(locator)
                and file in self.manifest and safe_path.is_relative_to(self.raw_root) and safe_path.is_file()):
            raise ValueError("Raw reference is unavailable or failed the local manifest check.")
        try:
            return dict(record=RawReader(self.root).get(reference), raw_ref=reference)
        except (OSError, KeyError, IndexError, ValueError) as exc:
            raise ValueError("The saved raw record could not be resolved.") from exc
