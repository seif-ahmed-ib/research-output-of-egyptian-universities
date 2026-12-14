"""Bounded, read-only views of the course evidence and classroom demonstrations."""

import csv
import hashlib
import inspect
import json
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, urlunsplit

import pandas as pd

from src import abstract_rebuilder, api, cleaning, collect, dates, files, integration, scraping, text_processing
from src.common import Audit, Context, WORK_COLUMNS, as_json

MATRIX = "docs/REQUIREMENTS_TRACEABILITY_MATRIX.csv"
CATEGORIES = ("Ingestion & provenance", "Profiling & cleaning", "Dates, transformation & text",
              "Integration & validation", "Visualization & publishing")
MEMBERS = ("Ahmed", "Abu Bakr", "Samira", "Rawda", "Mohamed", "Seif", "All six")
STATUSES = ("VERIFIED PASS", "PARTIAL", "FAIL", "NOT VERIFIED", "NOT APPLICABLE")
TABLES = {
    "matching": "data/interim/university_matching.csv",
    "balances": "reports/row_count_reconciliation.csv",
    "changes": "reports/cleaning_changelog.csv",
    "row-changes": "reports/row_change_log.csv",
    "joins": "reports/auxiliary_joins.csv",
    "arabic-names": "university_arabic_names.csv",
    "rejected-works": "data/rejected/rejected_works.csv",
    "rejected-ror": "data/rejected/rejected_ror_organizations.csv",
    "rejected-universities": "data/rejected/rejected_universities.csv",
    "rejected-dates": "data/rejected/rejected_integrated_works.csv",
}
EXCERPTS = {
    "normalize": text_processing.normalize_name,
    "abstract": abstract_rebuilder.rebuild_abstract, "doi": cleaning.normalize_doi,
    "matching": cleaning.match_name, "capital": cleaning.match_universities,
    "headings": scraping.parse_universities, "reshape": collect.openalex_row,
    "duplicates": cleaning.deduplicate, "dates": dates.parse_date, "topics": text_processing.tag_topics,
    "integration": integration.doi_merge, "balance": None, "manifest": files.verify_manifest,
    "pagination": collect.fetch_pages, "scraping": scraping.collect_wikipedia, "http": api.HttpClient.get,
}
DEMO_LABELS = {
    "missing": ("Missing-value handling", ""),
    "normalize": ("Text normalization", "  جامعةُ   القاهرة  "),
    "joins": ("Inner, left, right and full outer joins", ""),
    "relationships": ("Relationship extraction", ""),
    "groupby": ("GroupBy and distinct aggregation", ""),
    "validation": ("Validation failures", ""),
    "hash": ("SHA-256 verification", ""),
    "abstract": ("Abstract reconstruction", '{"University":[0],"research":[1],"is":[2],"documented":[3]}'),
    "doi": ("DOI normalization", "https://doi.org/10.1001/JAMANETWORKOPEN.2025.38385"),
    "matching": ("Fuzzy university matching", "Banha University"),
    "capital": ("Helwan / Capital University", ""), "headings": ("Wikipedia headings and groups", ""),
    "reshape": ("Nested affiliation reshaping", ""), "duplicates": ("Source deduplication", ""),
    "dates": ("Date normalization", '{"date-parts":[[2025,6]]}'),
    "topics": ("Keyword topics", "A study of patient outcomes and machine learning"),
    "integration": ("DOI integration", ""), "balance": ("Row-count reconciliation", ""),
}
FIGURE_DETAILS = {
    "01.png": ("Annual works for the six leading universities", "university_yearly_stats.csv; work_university.csv", "A single publication year supports institutional comparisons only."),
    "02.png": ("Top 15 foreign collaboration partners", "country_collaboration_stats.csv", "One publication may contribute to more than one partner."),
    "03.png": ("Publication counts by university group", "university_group_stats.csv", "Works may contribute once to each represented group."),
    "04.png": ("Missingness before and after cleaning", "openalex_works.csv; crossref_works.csv; cleaned source tables", "Blank cells and empty collections count as missing."),
    "05.png": ("Numeric distribution before and after cleaning", "openalex_works.csv; cleaned_openalex_works.csv", "Citation counts are measured at retrieval."),
    "06.png": ("Matched and source-only records in the DOI merge", "works.csv", "Source-only rows reflect the scope of the saved queries."),
}


def paginated(records, page, size, query=""):
    needle = query.casefold().strip()
    start = (page - 1) * size
    items, last = [], []
    count = 0
    for row in records:
        if needle and not any(needle in str(value).casefold() for value in row.values()):
            continue
        if count % size == 0:
            last = []
        last.append(row)
        if start <= count < start + size:
            items.append(row)
        count += 1
    pages = max(1, (count + size - 1) // size)
    return dict(items=items if page <= pages else last, total=count, page=min(page, pages), pages=pages)


class Evidence:
    def evidence_path(self, relative):
        path = self.root / relative
        return path if path.is_file() and path.resolve() == self.root.resolve() / relative else None

    def evidence_text(self, relative):
        path = self.evidence_path(relative)
        return path.read_text(encoding="utf-8-sig") if path else None

    def evidence_rows(self, relative):
        path = self.evidence_path(relative)
        if path:
            with path.open(encoding="utf-8-sig", newline="") as handle:
                yield from csv.DictReader(handle)

    def compliance(self, query, category, status, member, page, size):
        available = self.evidence_path(MATRIX) is not None
        rows = list(self.evidence_rows(MATRIX))
        summary = defaultdict(Counter)
        for row in rows:
            summary[row.get("Category", "")][row.get("Status", "")] += 1
        selected = (row for row in rows if (not category or row["Category"] == category)
                    and (not status or row["Status"] == status)
                    and (not member or member.casefold() in row["Responsible member"].casefold()))
        return dict(paginated(selected, page, size, query), available=available, summary=summary,
                    categories=CATEGORIES, statuses=STATUSES, members=MEMBERS)

    def manifest_rows(self):
        for row in self.evidence_rows("data/raw/MANIFEST.csv"):
            source = PurePosixPath(row["file"]).parts
            source = source[2] if len(source) > 2 else "unknown"
            url = urlsplit(row["source_url"])
            public_url = urlunsplit((url.scheme, url.hostname or "", url.path, "", "")) if url.scheme in {"https", "http"} else ""
            yield dict(row, source_url=public_url, source=source)

    def ingestion(self, source, query, page, size):
        manifest = list(self.manifest_rows())
        evaluations = self.evidence_text("reports/source_evaluation.md")
        history = self.evidence_text("docs/SOURCE_ACQUISITION_EVIDENCE.md")
        snapshots = {}
        for name in ("ror", "wikipedia", "openalex", "crossref"):
            items = [row for row in manifest if row["source"] == name]
            snapshots[name] = dict(files=len(items), records=sum(int(row["rows"]) for row in items),
                                   first=min((row["retrieved_at_utc"] for row in items), default=""),
                                   latest=max((row["retrieved_at_utc"] for row in items), default=""))
        settings = Context(self.root).config
        http = {name: settings["http"][name] for name in ("timeout_seconds", "max_retries", "backoff_seconds", "min_delay_seconds")}
        return dict(paginated((row for row in manifest if not source or row["source"] == source), page, size, query),
                    evaluations=evaluations, history=history, snapshots=snapshots, http=http,
                    available=self.evidence_path("data/raw/MANIFEST.csv") is not None)

    def verify_hash(self, name):
        if name not in self.manifest or not name.startswith("data/raw/"):
            return None
        entry = next((row for row in self.manifest_rows() if row["file"] == name), None)
        if entry is None:
            return None
        path = self.evidence_path(name)
        if path is None or not path.resolve().is_relative_to(self.raw_root):
            return dict(file=name, status="unavailable", expected=entry["sha256"], actual=None)
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        return dict(file=name, status="verified" if digest == entry["sha256"] else "mismatch",
                    expected=entry["sha256"], actual=digest)

    def evidence_table(self, kind, query, status, page, size):
        if kind == "analytical":
            text = self.evidence_text("reports/integration_report.md")
            rows = []
            columns = ("operation", "key", "join", "input", "output", "matched", "unmatched")
            for line in (text or "").splitlines():
                if line.startswith("|"):
                    cells = [cell.strip() for cell in line.strip("|").split("|")]
                    if len(cells) == len(columns) and cells[0] != "merge" and not cells[0].startswith("---"):
                        rows.append(dict(zip(columns, cells)))
            return dict(paginated(rows, page, size, query), available=text is not None)
        if kind == "profile":
            text = self.evidence_text("reports/data_quality_report.md")
            dataset, rows = "", []
            for line in (text or "").splitlines():
                if line.startswith("## "):
                    dataset = line[3:]
                elif line.startswith("|"):
                    values = [value.strip() for value in line.strip("|").split("|")]
                    if len(values) == 4 and values[1].isdigit():
                        rows.append(dict(zip(("dataset", "field", "missing", "missing %", "distinct"), [dataset, *values])))
            return dict(paginated(rows, page, size, query), available=text is not None)
        relative = TABLES[kind]
        rows = (row for row in self.evidence_rows(relative) if not status or row.get("status") == status)
        return dict(paginated(rows, page, size, query), available=self.evidence_path(relative) is not None)

    def official_figures(self):
        text = self.evidence_text("reports/visualization_notes.md") or ""
        findings = {part[:2]: " ".join(line for line in part.splitlines()[1:] if line and not line.startswith("!["))
                    for part in text.split("## Figure ")[1:]}
        out = []
        for figure in self.figures:
            detail = FIGURE_DETAILS.get(figure["name"])
            out.append(dict(figure, official=detail is not None, requirement=detail[0] if detail else "Supplementary profile",
                            inputs=detail[1] if detail else "works.csv", function="build_figures" if detail else "build_reports",
                            file="src/visualization.py" if detail else "src/profiling.py", limit=detail[2] if detail else "",
                            finding=findings.get(figure["name"][:2], "")))
        return out

    def excerpt(self, key):
        from src.validation import build_reconciliation

        obj = EXCERPTS[key] or build_reconciliation
        lines, start = inspect.getsourcelines(obj)
        return dict(file=f"src/{Path(inspect.getfile(obj)).name}", function=obj.__name__, start=start,
                    lines=lines[:85], truncated=len(lines) > 85)

    def demo(self, key, value):
        title, default = DEMO_LABELS[key]
        value = value or default
        label = "Educational example · Executes the pipeline function"
        if key in {"missing","normalize","joins","relationships","groupby","validation","hash"}:
            alternate = value == "alternate"
            left = pd.DataFrame({"key":["A","B","B"],"work":["W1","W2","W3" if alternate else "W2"]})
            right = pd.DataFrame({"key":["B","C"],"label":["Public","Private"]})
            excerpt_key = {"missing":"duplicates","normalize":"normalize","joins":"integration","relationships":"reshape",
                           "groupby":"balance","validation":"balance","hash":"manifest"}[key]
            if key == "missing":
                value = [None, "unknown", "5", "-2"] if alternate else [None, "", "0", "12"]
                numeric = pd.to_numeric(pd.Series(value), errors="coerce")
                result = numeric.astype(object).where(numeric.notna(), None).tolist()
            elif key == "normalize":
                result = text_processing.normalize_name(value)
            elif key == "joins":
                value = [left.to_dict("records"),right.to_dict("records")]
                result = {mode:left.merge(right,on="key",how=mode,indicator=True).fillna("Unavailable").to_dict("records")
                          for mode in ("inner","left","right","outer")}
            elif key == "relationships":
                value = ["A", "D", "D"] if alternate else ["A", "A", "B", "C"]
                from itertools import combinations
                result = list(combinations(sorted(set(value)),2))
            elif key == "groupby":
                value = left.to_dict("records")
                result = left.groupby("key")["work"].nunique().to_dict()
            elif key == "validation":
                value = left["work"].tolist()
                result = {"duplicate_work_keys": left.loc[left.work.duplicated(),"work"].tolist()}
            else:
                preferred = value if value in {"ror","wikipedia","crossref","openalex"} else "openalex"
                value = sorted(name for name in self.manifest if name.startswith(f"data/raw/{preferred}/"))[:1]
                result = self.verify_hash(value[0]) if value else None
                label = "Real manifest verification · Reads the selected registered payload"
            if key not in {"normalize", "hash"}:
                label = "Educational example · Related pipeline implementation below"
            return dict(title=title,label=label,input=value,result=result,excerpt=self.excerpt(excerpt_key))
        if key == "abstract":
            result = abstract_rebuilder.rebuild_abstract(json.loads(value))
        elif key == "doi":
            result = cleaning.normalize_doi(value)
        elif key == "dates":
            result = dates.parse_date(json.loads(value) if value.lstrip().startswith("{") else value)
        elif key in {"topics", "matching"}:
            config = Context(self.root).config
            if key == "topics":
                result = text_processing.tag_topics(value, config["text"]["topics"])
            else:
                universities = list(self.evidence_rows("data/interim/ror_universities.csv"))
                settings = config["matching"]
                result = {"algorithm": cleaning.match_name(value, "", universities, settings) if universities else None,
                          "fuzzy_threshold": settings["fuzzy_threshold"], "minimum_margin": settings["min_margin"],
                          "saved_decision": next((r for r in self.matches or [] if r["name"].casefold() == value.casefold()), None)}
                label = "Live match against saved ROR data · Manual decision shown separately"
        elif key == "capital":
            label = "Saved release evidence"
            result = {"ROR": next((r for r in self.evidence_rows("data/interim/ror_universities.csv") if r["ror_id"].endswith("00h55v928")), None),
                      "final": [r for r in self.matches or [] if "capital university" in r["name"].casefold() or "helwan" in r["name"].casefold()]}
        elif key == "headings":
            label = "Saved Wikipedia extraction · Heading, group and raw locator"
            result = {r["group"]: r for r in self.evidence_rows("data/interim/wikipedia_universities.csv")}
        elif key == "reshape":
            sample = {"authorships": [{"author": {"display_name": "Example"}, "institutions":
                       [{"display_name": "Example institution", "country_code": "EG"}, {"country_code": "GB"}]}]}
            row = collect.openalex_row(sample, "educational-example")
            result = {"input": sample, "institutions": row["institutions"], "countries": row["countries"]}
        elif key == "duplicates":
            example = dict.fromkeys(WORK_COLUMNS, "") | {"source_id": "example", "doi": "10.1234/example", "raw_ref": "A"}
            other = dict(example, raw_ref="B", title="A complete record", countries=as_json(["GB"]))
            audit = Audit()
            survivors = cleaning.deduplicate([example, other], "educational", audit)
            result = {"surviving_titles": [row["title"] for row in survivors], "rejected": audit.rejects,
                      "retained_refs": survivors[0]["contributor_raw_refs"]}
        elif key == "integration":
            label = "Educational join plus the observed release source counts"
            left = pd.DataFrame({"doi": ["10.1234/both", ""], "source_id": ["A", "B"]})
            right = pd.DataFrame({"doi": ["10.1234/both", "10.1234/right"], "source_id": ["C", "D"]})
            result = {"example": integration.doi_merge(left, right)[1], "release": dict(self.sources)}
        else:
            label = "Measured balances from the saved release"
            result = [r for r in self.reconciliation or [] if r["metric"] == "balance"]
        return dict(title=title, label=label, input=value, result=result, excerpt=self.excerpt(key))
