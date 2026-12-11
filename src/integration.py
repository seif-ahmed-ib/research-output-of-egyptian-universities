"""Merge OpenAlex and Crossref by DOI and link affiliations to universities by ROR (Member 2)."""
import hashlib

import pandas as pd

from .common import from_json, markdown_table, read_frame, read_rows, write_csv, write_text
from .logging_utils import get_logger

INTEGRATED_COLUMNS = ["work_id", "doi", "title", "raw_date", "work_type", "authorships", "institutions", "countries",
                      "abstract_inverted_index", "citation_count", "topics", "publisher", "source_presence",
                      "source_refs", "field_sources"]
MAPPING_COLUMNS = ["source", "source_id", "work_id", "raw_ref"]
UNMATCHED_AFFILIATION_COLUMNS = ["work_id", "source", "source_id", "raw_ref", "affiliation_locator", "institution_id",
                                 "institution_name", "ror_id", "country_code", "reason"]
# First source in each list wins when it has a value.
PRIORITY = {
    "doi": ["openalex", "crossref"], "title": ["openalex", "crossref"], "raw_date": ["openalex", "crossref"],
    "work_type": ["openalex", "crossref"], "authorships": ["openalex", "crossref"],
    "abstract_inverted_index": ["openalex", "crossref"], "citation_count": ["openalex", "crossref"],
    "topics": ["openalex"], "publisher": ["crossref", "openalex"],
}


def work_id(doi, source, source_id):
    """Stable ID: from the DOI when there is one, otherwise from source + source ID."""
    key = f"doi:{doi}" if doi else f"{source}:{source_id}"
    return "W-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def doi_merge(openalex: pd.DataFrame, crossref: pd.DataFrame):
    """One-to-one outer join on non-null DOI. Rows without DOI never match each other."""
    left = openalex.loc[openalex["doi"].notna() & openalex["doi"].ne(""), ["doi", "source_id"]]
    right = crossref.loc[crossref["doi"].notna() & crossref["doi"].ne(""), ["doi", "source_id"]]
    merged = left.merge(right, on="doi", how="outer", suffixes=("_openalex", "_crossref"),
                        validate="one_to_one", indicator=True)
    counts = merged["_merge"].value_counts()
    statistics = {
        "openalex_rows": len(openalex), "crossref_rows": len(crossref),
        "openalex_without_doi": len(openalex) - len(left),
        "crossref_without_doi": len(crossref) - len(right),
        "both": int(counts.get("both", 0)),
        "openalex_only": int(counts.get("left_only", 0)) + len(openalex) - len(left),
        "crossref_only": int(counts.get("right_only", 0)) + len(crossref) - len(right),
    }
    return merged, statistics


def combine(records):
    """records: {'openalex': row, 'crossref': row} (one or both) -> one integrated work."""
    present = sorted(records)
    first = records.get("openalex") or records.get("crossref")
    output, field_sources = {}, {}
    for field, order in PRIORITY.items():
        value = ""
        for source in order:
            if source in records and records[source][field] not in ("", "[]", "{}"):
                value, field_sources[field] = records[source][field], source
                break
        output[field] = value
    institutions, countries, refs = [], set(), []
    for source in present:
        row = records[source]
        countries.update(from_json(row["countries"], []))
        for item in from_json(row["institutions"], []):
            institutions.append(dict(item, source=source, source_id=row["source_id"]))
        refs += [{"source": source, "raw_ref": ref} for ref in from_json(row["contributor_raw_refs"], [])]
    output.update(
        work_id=work_id(output["doi"], first["source"], first["source_id"]), institutions=institutions,
        countries=sorted(countries), source_presence="both" if len(present) == 2 else f"{present[0]}_only",
        source_refs=refs, field_sources=field_sources)
    return output


def integrate(ctx):
    """Stage: merge, write the source-to-work mapping, check affiliations and report."""
    openalex = read_frame(ctx.interim("cleaned_openalex_works.csv"))
    crossref = read_frame(ctx.interim("cleaned_crossref_works.csv"))
    _, stats = doi_merge(openalex, crossref)  # checks key cardinality before building rows
    groups = {}
    for frame in (openalex, crossref):
        if frame["source_id"].duplicated().any() or frame["source_id"].eq("").any():
            raise ValueError("Accepted source IDs must be non-empty and unique within each source")
        for row in frame.to_dict("records"):
            key = row["doi"] or f"{row['source']}:{row['source_id']}"
            groups.setdefault(key, {})[row["source"]] = row
    university_rows = read_rows(ctx.interim("cleaned_universities.csv"))
    names = {r["university_id"]: r["name_en"] for r in university_rows}
    universities = set(names)
    if len(universities) != len(university_rows) or "" in universities:
        raise ValueError("University join requires unique, non-empty ROR IDs")
    egyptian = {r["ror_id"] for r in read_rows(ctx.interim("ror_egyptian_organizations.csv"))}
    works, mapping, unmatched, linked = [], [], [], set()
    affiliation_rows = matched_affiliations = missing_ror = unique_pairs = 0
    for key in sorted(groups):
        records = groups[key]
        work = combine(records)
        works.append(work)
        for source, row in sorted(records.items()):
            for source_id in from_json(row["contributor_source_ids"], []):
                mapping.append({"source": source, "source_id": source_id, "work_id": work["work_id"],
                                "raw_ref": from_json(row["contributor_raw_refs"], [])})
        work_universities = set()
        for item in work["institutions"]:
            affiliation_rows += 1
            ror = item.get("ror")
            missing_ror += not ror
            if ror in universities:
                matched_affiliations += 1
                linked.add(ror)
                work_universities.add(ror)
                continue
            if ror and ror not in egyptian:
                continue  # a foreign institution: counted through countries, not a university link
            if not ror and item.get("country_code") not in (None, "EG"):
                continue
            unmatched.append({
                "work_id": work["work_id"], "source": item["source"], "source_id": item["source_id"],
                "raw_ref": item.get("raw_ref") or records[item["source"]]["raw_ref"],
                "affiliation_locator": item.get("locator"), "institution_id": item.get("id"),
                "institution_name": item.get("name"), "ror_id": ror, "country_code": item.get("country_code"),
                "reason": "egyptian_organization_not_a_university" if ror else "affiliation_without_ror_id",
            })
        unique_pairs += len(work_universities)
    if len(works) != stats["both"] + stats["openalex_only"] + stats["crossref_only"]:
        raise ValueError("Materialized work count differs from the audited outer DOI join")
    if len({(r["source"], r["source_id"]) for r in mapping}) != len(mapping):
        raise ValueError("A source record has more than one mapping row")
    write_csv(ctx.interim("integrated_works.csv"), works, INTEGRATED_COLUMNS)
    write_csv(ctx.interim("source_work_mapping.csv"), mapping, MAPPING_COLUMNS)
    write_csv(ctx.interim("unmatched_affiliations.csv"), unmatched, UNMATCHED_AFFILIATION_COLUMNS)

    matching = read_rows(ctx.interim("university_matching.csv"))
    missing = [{"type": "wikipedia_name_not_matched", "name": m["name"], "ror_id": m["ror_id"], "detail": m["status"]}
               for m in matching if m["status"] != "accepted"]
    missing += [{"type": "university_without_works", "name": names[u], "ror_id": u, "detail": "no affiliation in the corpus"}
                for u in sorted(universities - linked)]
    write_csv(ctx.interim("unmatched_universities.csv"), missing, ["type", "name", "ror_id", "detail"])

    accepted_matches = [m for m in matching if m["status"] == "accepted"]
    wiki_rors = {m["ror_id"] for m in accepted_matches}
    if len(wiki_rors) != len(accepted_matches) or wiki_rors - universities or "" in wiki_rors:
        raise ValueError("Accepted Wikipedia matching must use unique in-scope ROR IDs")
    rows = [
        ("OpenAlex × Crossref", "Normalized DOI", "Full outer; one-to-one", f"{len(openalex)} + {len(crossref)}",
         len(works), stats["both"], f"{stats['openalex_only']} OpenAlex only; {stats['crossref_only']} Crossref only"),
        ("Source contributors → works", "Source + source ID → work ID", "Many-to-one mapping",
         f"{len(mapping)} contributors + {len(works)} targets", len(mapping), len(mapping), "0 unmapped contributors"),
        ("Affiliations → universities", "Affiliation ROR ID", "Many-to-one lookup; matched pairs emitted",
         f"{affiliation_rows} affiliations + {len(universities)} universities", f"{unique_pairs} distinct pairs before dates",
         f"{matched_affiliations} affiliations; {len(linked)} universities", f"{affiliation_rows - matched_affiliations} affiliations; {len(universities - linked)} universities"),
        ("Universities ← Wikipedia groups", "Accepted name decision → ROR ID", "Left enrichment; zero or one accepted match per side",
         f"{len(universities)} ROR + {len(matching)} Wikipedia rows", len(universities), len(wiki_rors),
         f"{len(universities - wiki_rors)} ROR; {len(matching) - len(wiki_rors)} Wikipedia rows without acceptance"),
    ]
    report = ["# Integration report", "", markdown_table(
        ["merge", "key", "join and cardinality", "input rows", "output rows", "matched", "unmatched"], rows),
              "", "## Main merge (DOI)", "",
              markdown_table(["status", "works"], [("both sources", stats["both"]),
                                                   ("OpenAlex only", stats["openalex_only"]),
                                                   ("Crossref only", stats["crossref_only"])]),
              "", f"Records without a DOI: OpenAlex {stats['openalex_without_doi']}, Crossref {stats['crossref_without_doi']}. "
              "They are kept and never matched to each other.", "",
              "The DOI join validates one-to-one cardinality with pandas. The contributor mapping enforces unique source and source-ID pairs. "
              "The affiliation lookup checks uniqueness of the university dimension. Duplicate affiliations within a work collapse to a single work–university pair.", "",
              f"Affiliations with no ROR ID: {missing_ror}. Missing or out-of-scope ROR IDs never create a university link. "
              "The unmatched-affiliations CSV is the review subset and excludes recognized foreign affiliations.", "",
              "The university matcher permits one accepted claim per ROR ID. Unlinked ROR records are retained with group Unknown, "
              "and may use the ROR founding year when a usable Wikipedia year is unavailable.", "",
              "Crossref was collected by (a) affiliation ROR search and (b) lookup of a bounded set of OpenAlex DOIs. "
              "'OpenAlex only' therefore does not prove a DOI is absent from Crossref, and 'Crossref only' covers only "
              "records whose publishers deposit ROR IDs.", "",
              "## Field priority", "", markdown_table(["field", "order"], [(k, " then ".join(v)) for k, v in PRIORITY.items()]),
              "", f"Unmatched-affiliation review subset: {len(unmatched)} rows (data/interim/unmatched_affiliations.csv).", ""]
    write_text(ctx.report("integration_report.md"), "\n".join(report))
    get_logger().info("integration both=%(both)d openalex_only=%(openalex_only)d crossref_only=%(crossref_only)d", stats)
