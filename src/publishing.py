"""Build a candidate release, validate it, publish it atomically and write the README (Member 6)."""
import shutil

from .common import markdown_table, read_frame, read_rows, write_csv, write_text
from .files import latest_run, read_manifest
from .logging_utils import get_logger
from .provenance import LINEAGE_COLUMNS, build_lineage
from .validation import build_reconciliation, run_checks, write_validation_report

TABLES = {  # published name -> interim file
    "works": "works.csv", "universities": "cleaned_universities.csv", "work_university": "work_university.csv",
    "work_country": "work_country.csv", "work_topic": "work_topic.csv",
    "university_yearly_stats": "university_yearly_stats.csv",
    "country_collaboration_stats": "country_collaboration_stats.csv",
    "university_group_stats": "university_group_stats.csv", "university_top_terms": "university_top_terms.csv",
}
DICTIONARY_COLUMNS = ["table_name", "column_name", "description", "data_type", "nullable", "allowed_values", "example",
                      "source", "is_primary_key", "is_foreign_key", "transformation_rule"]

# table, column, description, type, nullable, allowed, source, pk, fk, rule
DICTIONARY = [
    ("works", "work_id", "Stable work identifier", "text", "no", "W-<16 hex>", "pipeline", "yes", "", "SHA-1 of DOI, else of source and source ID"),
    ("works", "doi", "Normalized DOI", "text", "yes", "10.x/y", "OpenAlex, Crossref", "no", "", "prefix removed, lowercase, regex checked"),
    ("works", "title", "Work title", "text", "yes", "", "OpenAlex then Crossref", "no", "", "HTML tags and extra spaces removed"),
    ("works", "publication_date", "Publication date at its real precision", "text", "no", "YYYY[-MM[-DD]]", "OpenAlex then Crossref", "no", "", "no invented month or day"),
    ("works", "publication_year", "Publication year", "integer", "no", "inside config window", "derived", "no", "", "year of publication_date"),
    ("works", "date_precision", "Precision of the date", "text", "no", "year|month|day", "derived", "no", "", "number of date parts"),
    ("works", "work_type", "Type of work", "text", "no", "config work_types", "OpenAlex then Crossref", "no", "", "journal-article mapped to article"),
    ("works", "abstract", "Abstract text", "text", "yes", "", "OpenAlex, Crossref", "no", "", "rebuilt from word positions; complete preferred"),
    ("works", "citation_count", "Citations at retrieval time", "integer", "yes", ">= 0", "OpenAlex then Crossref", "no", "", "never summed across sources"),
    ("works", "source_presence", "Result of the DOI merge", "text", "no", "both|openalex_only|crossref_only", "derived", "no", "", "outer merge indicator"),
    ("works", "source_refs", "Raw records behind the row", "JSON list", "no", "", "pipeline", "no", "", "includes merged duplicates"),
    ("works", "field_sources", "Which source gave each field", "JSON object", "no", "", "pipeline", "no", "", "field priority"),
    ("works", "topics", "OpenAlex topics (native)", "JSON list", "no", "", "OpenAlex", "no", "", "kept apart from keyword topics"),
    ("universities", "university_id", "University identifier (equals ROR ID)", "text", "no", "ROR URL", "ROR", "yes", "", ""),
    ("universities", "ror_id", "ROR ID", "text", "no", "ROR URL", "ROR", "no", "", ""),
    ("universities", "name_ar", "Arabic name", "text", "yes", "", "ROR or sourced official name", "no", "", "ROR first; see university_arabic_names.csv and row change log for enrichment"),
    ("universities", "name_en", "English name", "text", "no", "", "ROR", "no", "", "ROR display name"),
    ("universities", "founding_year", "Founding year", "integer", "yes", "900..now", "Wikipedia then ROR", "no", "", ""),
    ("universities", "university_group", "Group from the Wikipedia section", "text", "no", "Public|National|Private|Unknown", "Wikipedia", "no", "", "accepted name match only"),
    ("universities", "country_code", "Country", "text", "no", "EG", "ROR", "no", "", ""),
    ("universities", "raw_ref", "Raw records behind the row", "JSON list", "no", "", "pipeline", "no", "", ""),
    ("work_university", "work_id", "Work", "text", "no", "", "derived", "yes", "works.work_id", "one pair per work and university"),
    ("work_university", "university_id", "Affiliated university", "text", "no", "", "OpenAlex, Crossref", "yes", "universities.university_id", "matched by ROR ID only"),
    ("work_country", "work_id", "Work", "text", "no", "", "derived", "yes", "works.work_id", ""),
    ("work_country", "country_code", "Foreign collaboration source code", "text", "no", "Two letters including ISO alpha-2 and user-assigned XK; EG excluded", "OpenAlex, ROR", "yes", "", "once per work; validates shape rather than ISO membership"),
    ("work_topic", "work_id", "Work", "text", "no", "", "derived", "yes", "works.work_id", ""),
    ("work_topic", "topic", "Keyword topic", "text", "no", "config topics or Unknown", "derived", "yes", "", "whole-word keyword lists"),
    ("university_yearly_stats", "university_id", "University", "text", "no", "", "derived", "yes", "universities.university_id", ""),
    ("university_yearly_stats", "publication_year", "Year", "integer", "no", "", "derived", "yes", "", ""),
    ("university_yearly_stats", "works", "Distinct works", "integer", "no", ">= 0", "derived", "no", "", "zero only for fully collected years"),
    ("country_collaboration_stats", "country_code", "Foreign collaboration source code", "text", "no", "See work_country.country_code", "derived", "yes", "", ""),
    ("country_collaboration_stats", "works", "Distinct works", "integer", "no", ">= 1", "derived", "no", "", ""),
    ("university_group_stats", "group", "University group", "text", "no", "Public|National|Private|Unknown", "derived", "yes", "", ""),
    ("university_group_stats", "works", "Distinct works in the group", "integer", "no", ">= 0", "derived", "no", "", "a work counts once per group"),
    ("university_top_terms", "university_id", "University", "text", "no", "", "derived", "yes", "universities.university_id", ""),
    ("university_top_terms", "term", "Frequent abstract term", "text", "no", "", "derived", "yes", "", "stopwords removed"),
    ("university_top_terms", "frequency", "Occurrences", "integer", "no", ">= 1", "derived", "no", "", "each work once per university"),
] + [("row_lineage", column, description, "text", nullable, "", "pipeline", "no", "", "") for column, description, nullable in [
    ("table_name", "Final table (links and statistics trace through works and universities)", "no"),
    ("row_key", "work_id or university_id", "no"), ("source", "Source name", "no"), ("source_id", "ID in the source", "no"),
    ("raw_ref", "Raw file and position", "no"), ("doi", "DOI of the work", "yes"), ("ror_id", "ROR ID", "yes"),
    ("change_ids", "Rows of reports/row_change_log.csv", "no"), ("integration_rule", "How the record joined the row", "no"),
    ("field_names", "Fields taken from this record", "no")]]


def dictionary_rows(candidate):
    rows, frames = [], {}
    for table, column, description, kind, nullable, allowed, source, pk, fk, rule in DICTIONARY:
        if table not in frames:
            frames[table] = read_frame(candidate / f"{table}.csv")
        data = frames[table]
        values = data.loc[data[column] != "", column]
        rows.append({"table_name": table, "column_name": column, "description": description, "data_type": kind,
                     "nullable": nullable, "allowed_values": allowed, "example": values.iloc[0][:80] if len(values) else "",
                     "source": source, "is_primary_key": pk, "is_foreign_key": "yes: " + fk if fk else "no",
                     "transformation_rule": rule})
    return rows


def publish(ctx, synthetic=False):
    """Stage: reconcile -> candidate -> validate -> promote. A failure leaves data/final untouched."""
    build_reconciliation(ctx)
    candidate = ctx.path("data", "_candidate")
    shutil.rmtree(candidate, ignore_errors=True)
    candidate.mkdir(parents=True)
    for name, file in TABLES.items():
        shutil.copyfile(ctx.interim(file), candidate / f"{name}.csv")
    lineage = build_lineage(ctx, read_rows(candidate / "works.csv"), read_rows(candidate / "universities.csv"))
    write_csv(candidate / "row_lineage.csv", lineage, LINEAGE_COLUMNS)
    write_csv(candidate / "data_dictionary.csv", dictionary_rows(candidate), DICTIONARY_COLUMNS)
    results = run_checks(ctx, candidate, {(d[0], d[1]) for d in DICTIONARY}, synthetic)
    failed = write_validation_report(ctx, results, synthetic)
    if failed:
        raise SystemExit(f"Publication blocked, previous data/final kept. Failed checks: {', '.join(failed)}")
    final, previous = ctx.path("data", "final"), ctx.path("data", "_previous_final")
    if any(final.glob("*.csv")):
        shutil.rmtree(previous, ignore_errors=True)
        final.rename(previous)
    else:
        shutil.rmtree(final, ignore_errors=True)
    candidate.rename(final)
    write_readme(ctx, synthetic)
    get_logger().info("published %d tables to data/final", len(TABLES) + 2)


def write_readme(ctx, synthetic):
    """README.md from docs/readme_template.md; every number is computed here."""
    template_path = ctx.path("docs", "readme_template.md")
    if not template_path.exists():
        return
    reconciliation = read_rows(ctx.report("row_count_reconciliation.csv"))
    value = {(r["dataset"], r["stage"], r["metric"]): r["count"] for r in reconciliation}
    manifest = read_manifest(ctx.root)
    counts = markdown_table(["source", "raw records", "rejected", "accepted"], [
        (s, value[(s, "raw", "records")], value[(s, "clean", "rejected")], value[(s, "clean", "accepted")])
        for s in ("openalex", "crossref")] + [
        (f"Wikipedia names ({value[('wikipedia', 'match', 'unmatched')]} unmatched, "
         f"{value[('wikipedia', 'match', 'needs_review')]} to review)", len(read_rows(ctx.interim("wikipedia_universities.csv"))),
         value[("wikipedia", "match", "rejected")], value[("wikipedia", "match", "accepted")])])
    notes = ctx.report("visualization_notes.md").read_text(encoding="utf-8").split("## Figure ")[1:]
    figures = "\n".join(f"- **{part[:2]}** ([figure](reports/figures/{part[:2]}.png)): {part.strip().splitlines()[-1]}"
                        for part in notes)
    runs = {s: latest_run(ctx.root, s) for s in ("openalex", "crossref", "ror", "wikipedia")}
    final = ctx.path("data", "final")
    sizes = markdown_table(["final table", "rows", "columns"], [
        (p.stem, len(read_frame(p)), len(read_frame(p).columns)) for p in sorted(final.glob("*.csv"))])
    matched = read_rows(ctx.interim("university_matching.csv"))
    replacements = {
        "banner": "> **SYNTHETIC TEST DATA. These numbers are not research results.**\n" if synthetic else "",
        "window": (str(ctx.config["scope"]["start_year"]) if ctx.config["scope"]["start_year"] == ctx.config["scope"]["end_year"]
                   else f"{ctx.config['scope']['start_year']}-{ctx.config['scope']['end_year']}"),
        "window_note": ("The single-year window supports institutional comparison only. Confirm the instructor-assigned date window before submission."
                        if len(ctx.years()) == 1 else "The plotted years follow the configured study window."),
        "types": ", ".join(ctx.config["scope"]["work_types"]),
        "counts": counts,
        "works_line": (f"{value[('works', 'integrate', 'works')]} works after the DOI merge "
                       f"({value[('works', 'integrate', 'merged_pairs')]} merged pairs), "
                       f"{value[('works', 'dates', 'rejected')]} rejected on dates, "
                       f"**{value[('works', 'final', 'works')]} final works**.\n\n"
                       f"ROR: {sum(int(m['rows']) for m in manifest if m['file'] in runs['ror']['files'])} organizations in the dump, "
                       f"{len(read_rows(ctx.interim('ror_egyptian_organizations.csv')))} Egyptian, "
                       f"{len(read_rows(ctx.rejected('rejected_ror_organizations.csv')))} excluded as non-universities, "
                       f"{len(read_rows(final / 'universities.csv'))} universities."),
        "sizes": sizes, "figures": figures,
        "status": "; ".join(f"{s}: {r['status']}" for s, r in runs.items()),
        "lookup_limit": str(runs["crossref"].get("lookup_limit") or "all"),
        "retrieved": min(m["retrieved_at_utc"] for m in manifest),
        "threshold": str(ctx.config["matching"]["fuzzy_threshold"]),
        "margin": str(ctx.config["matching"]["min_margin"]),
        "review_count": str(sum(m["status"] == "needs_review" for m in matched)),
        "unmatched_count": str(sum(m["status"] == "unmatched" for m in matched)),
        "universities": str(len(read_rows(final / "universities.csv"))),
    }
    text = template_path.read_text(encoding="utf-8")
    for key, replacement in replacements.items():
        text = text.replace("{{" + key + "}}", replacement)
    write_text(ctx.path("README.md"), text)
