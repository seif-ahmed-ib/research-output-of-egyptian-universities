"""Row-count reconciliation and the validation gate (Member 6)."""
import pandas as pd

from .common import current_year, from_json, markdown_table, read_frame, read_rows, write_csv, write_text
from .dates import parse_date
from .files import latest_run, read_manifest, verify_manifest
from .logging_utils import get_logger
from .provenance import RawReader
from .transformation import compute_statistics, covered_years

ROR_ID = r"https://ror\.org/0[a-z0-9]{6}\d{2}"
DOI = r"10\.\d{4,9}/\S+"


def build_reconciliation(ctx):
    """reports/row_count_reconciliation.csv; rows with metric 'balance' must equal zero."""
    rows = []

    def add(dataset, stage, metric, count, notes=""):
        rows.append({"dataset": dataset, "stage": stage, "metric": metric, "count": count, "notes": notes})

    manifest = {m["file"]: m for m in read_manifest(ctx.root)}
    ror_raw = sum(int(manifest[f]["rows"]) for f in latest_run(ctx.root, "ror")["files"])
    ror_indexed = len(read_frame(ctx.interim("ror_countries.csv")))
    egyptian = len(read_frame(ctx.interim("ror_egyptian_organizations.csv")))
    ror_retained = len(read_frame(ctx.interim("ror_universities.csv")))
    ror_rejected = len(read_frame(ctx.rejected("rejected_ror_organizations.csv")))
    add("ror", "raw", "records", ror_raw)
    add("ror", "extract", "indexed", ror_indexed)
    add("ror", "extract", "outside_egypt", ror_indexed - egyptian, "retained in the country index")
    add("ror", "extract", "balance", ror_raw - ror_indexed, "manifest - indexed ROR IDs")
    add("ror", "scope", "egyptian", egyptian)
    add("ror", "scope", "selected", ror_retained)
    add("ror", "scope", "rejected", ror_rejected)
    add("ror", "scope", "balance", egyptian - ror_retained - ror_rejected, "Egyptian - selected - rejected")
    rejected = read_frame(ctx.rejected("rejected_works.csv"))
    for source in ("openalex", "crossref"):
        raw = sum(int(manifest[f]["rows"]) for f in latest_run(ctx.root, source)["files"])
        extracted = len(read_frame(ctx.interim(f"{source}_works.csv")))
        accepted = len(read_frame(ctx.interim(f"cleaned_{source}_works.csv")))
        dropped = int((rejected["source"] == source).sum())
        add(source, "raw", "records", raw)
        add(source, "extract", "records", extracted)
        add(source, "clean", "accepted", accepted)
        add(source, "clean", "rejected", dropped, "includes duplicates and eligibility")
        add(source, "extract", "balance", raw - extracted, "raw - extracted")
        add(source, "clean", "balance", extracted - accepted - dropped, "extracted - accepted - rejected")
    integrated = read_frame(ctx.interim("integrated_works.csv"))
    accepted_total = sum(len(read_frame(ctx.interim(f"cleaned_{s}_works.csv"))) for s in ("openalex", "crossref"))
    both = int((integrated["source_presence"] == "both").sum())
    final = len(read_frame(ctx.interim("works.csv")))
    dated = len(read_frame(ctx.rejected("rejected_integrated_works.csv")))
    add("works", "integrate", "works", len(integrated))
    add("works", "integrate", "merged_pairs", both, "one work from two accepted records")
    add("works", "integrate", "balance", accepted_total - both - len(integrated), "accepted - pairs - works")
    add("works", "dates", "rejected", dated)
    add("works", "final", "works", final)
    add("works", "final", "balance", len(integrated) - dated - final, "works - rejected - final")
    wiki = len(read_frame(ctx.interim("wikipedia_universities.csv")))
    wiki_raw = sum(int(manifest[f]["rows"]) for f in latest_run(ctx.root, "wikipedia")["files"])
    add("wikipedia", "raw", "records", wiki_raw)
    add("wikipedia", "extract", "balance", wiki_raw - wiki, "recorded parsed rows - offline parsed rows")
    matching = read_frame(ctx.interim("university_matching.csv"))
    for status in ["accepted", "needs_review", "unmatched", "rejected"]:
        add("wikipedia", "match", status, int((matching["status"] == status).sum()))
    add("wikipedia", "match", "balance", wiki - len(matching), "parsed - decisions")
    wiki_rejected = len(read_frame(ctx.rejected("rejected_universities.csv")))
    add("wikipedia", "reject_log", "balance", int((matching["status"] == "rejected").sum()) - wiki_rejected,
        "rejected decisions - saved rejected rows")
    add("universities", "final", "records", len(read_frame(ctx.interim("cleaned_universities.csv"))))
    write_csv(ctx.report("row_count_reconciliation.csv"), rows, ["dataset", "stage", "metric", "count", "notes"])


def run_checks(ctx, candidate, dictionary_columns, synthetic):
    """Return [(name, failing_rows, critical, rule)] for the candidate release folder."""
    scope = ctx.config["scope"]
    results = []

    def check(name, failing, rule, critical=True):
        results.append({"name": name, "failing_rows": int(failing), "critical": critical, "rule": rule})

    table = lambda name: read_frame(candidate / f"{name}.csv")
    works, universities = table("works"), table("universities")
    links, countries, topics = table("work_university"), table("work_country"), table("work_topic")
    work_ids, university_ids = set(works["work_id"]), set(universities["university_id"])

    check("raw_files_match_manifest", len(verify_manifest(ctx.root)), "every raw file has its recorded SHA-256")
    check("dataset_not_empty", int(works.empty) + int(universities.empty) + int(links.empty),
          "works, universities and links have rows")
    check("work_id_unique", works["work_id"].duplicated().sum() + (works["work_id"] == "").sum(), "primary key")
    present = works.loc[works["doi"] != "", "doi"]
    check("doi_valid_and_unique", present.duplicated().sum() + (~present.str.fullmatch(DOI)).sum(),
          "non-null DOI matches 10.x/y and appears once")
    bad_dates = 0
    for row in works.to_dict("records"):
        value, year, precision = parse_date(row["publication_date"])
        bad_dates += not (value == row["publication_date"] and str(year) == row["publication_year"]
                          and precision == row["date_precision"]
                          and scope["min_valid_year"] <= year <= current_year()
                          and scope["start_year"] <= year <= scope["end_year"])
    check("publication_year_in_range", bad_dates, "valid date, matching precision, 1950..now and inside the window")
    check("citation_count_non_negative", (~works["citation_count"].str.fullmatch(r"\d*")).sum(), "null or integer >= 0")
    check("work_type_allowed", (~works["work_type"].isin(scope["work_types"])).sum(), "type listed in config")
    check("source_presence_valid", (~works["source_presence"].isin(["both", "openalex_only", "crossref_only"])).sum(),
          "known merge status")
    check("university_id_unique_and_ror", universities["university_id"].duplicated().sum()
          + (~universities["university_id"].str.fullmatch(ROR_ID)).sum(), "unique ROR ID")
    check("university_group_allowed",
          (~universities["university_group"].isin(["Public", "National", "Private", "Unknown"])).sum(), "four values")
    check("work_university_pair_unique", links.duplicated(["work_id", "university_id"]).sum(),
          "a work counts once per university")
    check("work_university_foreign_keys", (~links["work_id"].isin(work_ids)).sum()
          + (~links["university_id"].isin(university_ids)).sum(), "both keys exist")
    check("work_country_valid", countries.duplicated().sum() + (~countries["work_id"].isin(work_ids)).sum()
          + (~countries["country_code"].str.fullmatch("[A-Z]{2}")).sum() + (countries["country_code"] == "EG").sum(),
          "unique two-letter country source code on an existing work, supports XK, excludes EG")
    check("work_topic_valid", topics.duplicated().sum() + (~topics["work_id"].isin(work_ids)).sum()
          + (~topics["topic"].isin([*ctx.config["text"]["topics"], "Unknown"])).sum(), "configured topics only")

    balance = [r for r in read_rows(ctx.report("row_count_reconciliation.csv")) if r["metric"] == "balance"]
    check("row_counts_reconcile", sum(r["count"] != "0" for r in balance), "raw = accepted + rejected at every step")

    yearly, by_country, by_group = compute_statistics(works, links, countries, universities, ctx.years(),
                                                      covered_years(ctx))
    wrong = 0
    for name, expected in [("university_yearly_stats", yearly), ("country_collaboration_stats", by_country),
                           ("university_group_stats", by_group)]:
        actual = table(name)
        wanted = pd.DataFrame(expected, columns=actual.columns).astype(str).reset_index(drop=True)
        wrong += 0 if actual.reset_index(drop=True).equals(wanted.astype(actual.dtypes)) else 1
    check("statistics_recompute", wrong, "published statistics equal a fresh computation from the link tables")

    lineage = table("row_lineage")
    traced = {t: set(lineage.loc[lineage["table_name"] == t, "row_key"]) for t in ["works", "universities"]}
    broken = len(work_ids - traced["works"]) + len(university_ids - traced["universities"])
    reader, current = RawReader(ctx.root), ""
    for ref in sorted(lineage["raw_ref"].unique()):
        if ref.split("#")[0] != current:  # keep only one raw file in memory
            reader, current = RawReader(ctx.root), ref.split("#")[0]
        try:
            reader.get(ref)
        except (KeyError, IndexError, ValueError, OSError):
            broken += 1
    check("lineage_complete_and_resolvable", broken, "every final row points to an existing raw record")

    undocumented = 0
    for path in sorted(candidate.glob("*.csv")):
        if path.stem != "data_dictionary":
            for column in read_frame(path).columns:
                undocumented += (path.stem, column) not in dictionary_columns
    check("data_dictionary_complete", undocumented, "every published column is described")
    check("six_figures_exist", sum(not (ctx.report("figures") / f"{n:02d}.png").exists() for n in range(1, 7)),
          "figures 01..06 were generated")
    check("source_refs_present", sum(not from_json(v, []) for v in works["source_refs"]),
          "every work lists its raw source records")

    incomplete = [s for s in ("openalex", "crossref") if latest_run(ctx.root, s)["status"] != "complete"]
    check("collection_runs_complete", len(incomplete), "warning: partial collection must be stated in the README", False)
    check("groups_detected_on_wikipedia", int(not universities["university_group"].isin(
        ["Public", "National", "Private"]).any()), "warning: headings gave at least one group", False)
    check("real_data", int(synthetic), "warning: synthetic test data is never a research release", False)
    return results


def write_validation_report(ctx, results, synthetic):
    rows = [(r["name"], "yes" if r["failing_rows"] == 0 else "no", r["failing_rows"],
             "critical" if r["critical"] else "warning", r["rule"]) for r in results]
    failed = [r["name"] for r in results if r["critical"] and r["failing_rows"]]
    text = ["# Validation report", ""]
    if synthetic:
        text += ["**SYNTHETIC TEST DATA - not research results.**", ""]
    text += [markdown_table(["check", "passed", "failing_rows", "severity", "rule"], rows), "",
             f"Critical failures: {', '.join(failed) if failed else 'none'}.", ""]
    write_text(ctx.report("validation_report.md"), "\n".join(text))
    for result in results:
        if result["failing_rows"]:
            get_logger().warning("validation failed %s failing_rows=%d", result["name"], result["failing_rows"])
    return failed

