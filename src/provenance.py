"""Row lineage and the trace command used at the defense (Member 6)."""
import json
import random

from bs4 import BeautifulSoup

from .common import from_json, read_rows
from .files import load_ror_json, read_raw_json
from .scraping import SKIPPED_CONTAINERS

LINEAGE_COLUMNS = ["table_name", "row_key", "source", "source_id", "raw_ref", "doi", "ror_id", "change_ids",
                   "integration_rule", "field_names"]


class RawReader:
    """Resolve a raw_ref back to the original record, caching each raw file."""

    def __init__(self, root):
        self.root = root
        self.cache = {}

    def get(self, raw_ref):
        file, locator = raw_ref.split("#", 1)
        if locator.startswith("/"):
            if file not in self.cache:
                self.cache[file] = read_raw_json(self.root, file)
            value = self.cache[file]
            for part in locator.strip("/").split("/"):
                value = value[int(part)] if isinstance(value, list) else value[part]
            return value
        if locator.startswith("ror:"):
            if file not in self.cache:
                self.cache[file] = {o["id"]: o for o in load_ror_json((self.root / file).read_bytes())}
            return self.cache[file][locator[4:]]
        kind, outer, inner = locator.split("[")[0], int(locator.split("[")[1].split("]")[0]), \
            int(locator.rsplit("[", 1)[1].rstrip("]"))
        if file not in self.cache:
            soup = BeautifulSoup((self.root / file).read_bytes(), "lxml")
            self.cache[file] = soup.select_one("div.mw-parser-output") or soup.body
        body = self.cache[file]
        skip = lambda e: e.find_parent("table") or e.find_parent(class_=SKIPPED_CONTAINERS)
        elements = [e for e in body.find_all("table" if kind == "table" else "ul") if not skip(e)]
        item = elements[outer].find_all("tr")[inner] if kind == "table" else \
            elements[outer].find_all("li", recursive=False)[inner]
        return item.get_text(" | ", strip=True)


def build_lineage(ctx, works, universities):
    """One row per (final row, contributing raw record)."""
    from .join_audit import lookup, record_lookups

    changes = {}
    official_names = set()
    for change in read_rows(ctx.report("row_change_log.csv")):
        changes.setdefault(change["raw_ref"], []).append(change["change_id"])
        if change["step"] == "enrich" and change["column"] == "name_ar":
            official_names.add(change["raw_ref"])
    source_ids = {}
    for row in read_rows(ctx.interim("source_work_mapping.csv")):
        for ref in from_json(row["raw_ref"], []):
            source_ids.setdefault(ref, row["source_id"])
    for source in ("openalex", "crossref"):  # exact ID of each physical record
        for row in read_rows(ctx.interim(f"{source}_works.csv")):
            source_ids[row["raw_ref"]] = row["source_id"]
    lineage = []
    for work in works:
        fields = from_json(work["field_sources"], {})
        for ref in from_json(work["source_refs"], []):
            lineage.append({
                "table_name": "works", "row_key": work["work_id"], "source": ref["source"],
                "source_id": source_ids.get(ref["raw_ref"], ""), "raw_ref": ref["raw_ref"], "doi": work["doi"],
                "change_ids": changes.get(ref["raw_ref"], []),
                "integration_rule": "DOI one-to-one merge" if work["source_presence"] == "both" else "single source",
                "field_names": sorted(f for f, s in fields.items() if s == ref["source"]),
            })
    for university in universities:
        for ref in from_json(university["raw_ref"], []):
            source = ref.split("/")[2]
            lineage.append({
                "table_name": "universities", "row_key": university["university_id"], "source": source,
                "source_id": university["ror_id"], "raw_ref": ref, "ror_id": university["ror_id"],
                "change_ids": changes.get(ref, []),
                "integration_rule": "ROR record" if source == "ror" else "name match (university_matching.csv)",
                "field_names": (["name_en"] if ref in official_names else ["name_ar", "name_en"])
                if source == "ror" else ["founding_year", "university_group"],
            })
    record_lookups(ctx, "publish",
        lookup("Resolve physical source IDs", ("Work lineage raw pointers", "API extracts and contributor mapping"),
               "raw_ref", [row["raw_ref"] for row in lineage if row["table_name"] == "works"], list(source_ids),
               sum(row["table_name"] == "works" for row in lineage), missing="Blank source ID if unresolved; raw locator still validated",
               duplicates="Physical extract IDs override contributor-map fallbacks"),
        lookup("Attach change IDs", ("Final lineage raw pointers", "row_change_log.csv"), "raw_ref",
               [row["raw_ref"] for row in lineage], [ref for ref, ids in changes.items() for _ in ids], len(lineage),
               missing="Keep lineage row with an empty change list", duplicates="One entry per change ID", many=True))
    return lineage


def trace(ctx, table, key):
    """Return a printable trace of one final row back to the raw files and change log."""
    reader = RawReader(ctx.root)
    final = ctx.path("data", "final")
    rows = read_rows(final / f"{table}.csv")
    first_column = list(rows[0])[0] if rows else ""
    matches = [r for r in rows if "|".join(r.values()).startswith(key) or r[first_column] == key]
    if not matches:
        return f"No row with key {key} in {table}"
    row = matches[0]
    out = [f"=== final {table} row ===", json.dumps(row, ensure_ascii=False, indent=1)[:3000]]
    work_ids = [row["work_id"]] if "work_id" in row else []
    university_id = row.get("university_id", "")
    if not work_ids and table.endswith("stats"):
        links = read_rows(final / "work_university.csv")
        if "university_id" in row:
            years = {w["work_id"]: w["publication_year"] for w in read_rows(final / "works.csv")}
            work_ids = [l["work_id"] for l in links if l["university_id"] == university_id
                        and years[l["work_id"]] == row.get("publication_year", years[l["work_id"]])]
        elif "country_code" in row:
            work_ids = [l["work_id"] for l in read_rows(final / "work_country.csv")
                        if l["country_code"] == row["country_code"]]
        else:
            members = {u["university_id"] for u in read_rows(final / "universities.csv")
                       if u["university_group"] == row["group"]}
            work_ids = sorted({l["work_id"] for l in links if l["university_id"] in members})
        out.append(f"This number counts {len(work_ids)} distinct works; tracing the first one.")
    lineage = read_rows(final / "row_lineage.csv")
    keys = {("works", w) for w in work_ids[:1]} | ({("universities", university_id)} if university_id else set())
    changes = {c["change_id"]: c for c in read_rows(ctx.report("row_change_log.csv"))}
    for item in lineage:
        if (item["table_name"], item["row_key"]) not in keys:
            continue
        out += ["", f"--- {item['source']} | {item['raw_ref']} ---", f"rule: {item['integration_rule']}; "
                f"fields taken: {item['field_names']}",
                json.dumps(reader.get(item["raw_ref"]), ensure_ascii=False)[:1500]]
        for change_id in from_json(item["change_ids"], []):
            change = changes[change_id]
            out.append(f"  change {change_id} {change['column']}: '{change['before_value']}' -> "
                       f"'{change['after_value']}' ({change['reason']})")
    return "\n".join(out)


def random_keys(ctx, count, seed):
    rows = read_rows(ctx.path("data", "final", "works.csv"))
    return [r["work_id"] for r in random.Random(seed).sample(rows, min(count, len(rows)))]
