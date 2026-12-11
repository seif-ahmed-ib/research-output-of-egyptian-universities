"""Candidate works, link tables and statistics (Member 5)."""
import re

from .common import REJECT_COLUMNS, Audit, from_json, markdown_table, read_frame, read_rows, write_csv, write_text
from .dates import check_year, parse_date
from .files import latest_run
from .join_audit import lookup, record_lookups
from .logging_utils import get_logger

WORKS_COLUMNS = ["work_id", "doi", "title", "publication_date", "publication_year", "date_precision", "work_type",
                 "abstract", "citation_count", "source_presence", "source_refs", "field_sources", "topics"]


def select_abstract(candidates):
    """Complete beats partial, then OpenAlex before Crossref, then source ID (deterministic)."""
    usable = [c for c in candidates if c["abstract"]]
    usable.sort(key=lambda c: (c["status"] != "complete", c["source"] != "openalex", c["source_id"]))
    return usable[0]["abstract"] if usable else ""


def prepare_works(ctx):
    """Stage: dates, abstracts, then the link tables for accepted works only."""
    audit = Audit()
    abstract_rows = read_rows(ctx.interim("reconstructed_abstracts.csv"))
    abstract_keys = [(r["source"], r["source_id"]) for r in abstract_rows]
    abstracts = dict(zip(abstract_keys, abstract_rows))
    tags = {}
    tag_keys = []
    for row in read_rows(ctx.interim("research_topics.csv")):
        key = (row["source"], row["source_id"])
        tag_keys.append(key)
        tags.setdefault(key, set()).add(row["topic"])
    mapping = {}
    for row in read_rows(ctx.interim("source_work_mapping.csv")):
        mapping.setdefault(row["work_id"], []).append((row["source"], row["source_id"]))
    universities = {r["university_id"] for r in read_rows(ctx.interim("cleaned_universities.csv"))}

    works, university_links, country_links, topic_links = [], [], [], []
    integrated_ids, contributor_keys = [], []
    for row in read_rows(ctx.interim("integrated_works.csv")):
        work_id = row["work_id"]
        integrated_ids.append(work_id)
        value, year, precision = parse_date(from_json(row["raw_date"]))
        reason = precision if value is None else check_year(year, ctx.config["scope"])
        if reason:
            audit.reject(row["source_presence"], work_id, row["source_refs"], "dates", reason)
            continue
        keys = mapping.get(work_id, [])
        contributor_keys.extend(keys)
        topics = set().union(*(tags.get(key, set()) for key in keys)) if keys else set()
        topics = sorted(topics - {"Unknown"}) or ["Unknown"]
        works.append({
            "work_id": work_id, "doi": row["doi"], "title": row["title"], "publication_date": value,
            "publication_year": year, "date_precision": precision, "work_type": row["work_type"],
            "abstract": select_abstract([abstracts[k] for k in keys if k in abstracts]),
            "citation_count": row["citation_count"], "source_presence": row["source_presence"],
            "source_refs": row["source_refs"], "field_sources": row["field_sources"],
            "topics": from_json(row["topics"], []),  # source-native OpenAlex topics, kept separate
        })
        linked = {i.get("ror") for i in from_json(row["institutions"], [])} & universities
        university_links += [{"work_id": work_id, "university_id": u} for u in sorted(linked)]
        countries = {c.upper() for c in from_json(row["countries"], []) if re.fullmatch("[A-Za-z]{2}", c or "")}
        country_links += [{"work_id": work_id, "country_code": c} for c in sorted(countries - {"EG"})]
        topic_links += [{"work_id": work_id, "topic": t} for t in topics]

    write_csv(ctx.interim("works.csv"), works, WORKS_COLUMNS)
    write_csv(ctx.interim("work_university.csv"), university_links, ["work_id", "university_id"])
    write_csv(ctx.interim("work_country.csv"), country_links, ["work_id", "country_code"])
    write_csv(ctx.interim("work_topic.csv"), topic_links, ["work_id", "topic"])
    write_csv(ctx.rejected("rejected_integrated_works.csv"), audit.rejects, REJECT_COLUMNS)
    record_lookups(ctx, "transform",
        lookup("Attach source contributors", ("integrated_works.csv", "source_work_mapping.csv"), "work_id",
               integrated_ids, [work for work, keys in mapping.items() for _ in keys], len(contributor_keys),
               missing="Retain work with no contributors", duplicates="Integration checks composite source IDs", many=True),
        lookup("Select publication abstract", ("Eligible contributor keys", "reconstructed_abstracts.csv"), "source + source_id",
               contributor_keys, abstract_keys, len(works), missing="Leave abstract empty if no usable source",
               duplicates="One source record per key; choose complete first, then OpenAlex and source ID"),
        lookup("Combine keyword topics", ("Eligible contributor keys", "research_topics.csv"), "source + source_id",
               contributor_keys, tag_keys, len(topic_links), missing="Use Unknown if no recognized topic",
               duplicates="Sets de-duplicate topics at work grain", many=True))
    get_logger().info("transform works=%d rejected_dates=%d university_links=%d", len(works), len(audit.rejects),
                      len(university_links))


def statistics_merge(left, right, key, label, audit):
    known_keys = right.loc[right[key].notna() & right[key].ne("")]
    merged = left.merge(known_keys, on=key, validate="many_to_one")
    if audit is not None:
        matched_right = merged[key].nunique()
        audit.append((label, key, "Inner; many-to-one", f"{len(left)} links + {len(right)} right rows",
                      len(merged), f"{len(merged)} links; {matched_right} right rows",
                      f"{len(left) - len(merged)} links; {len(right) - matched_right} right rows"))
    return merged


def compute_statistics(works, university_links, country_links, universities, years, covered_years, join_audit=None):
    """All aggregates count DISTINCT works. Also used by validation to recompute them."""
    pairs = statistics_merge(university_links.drop_duplicates(), works[["work_id", "publication_year"]],
                             "work_id", "University links → publication years", join_audit)
    yearly = pairs.groupby(["university_id", "publication_year"])["work_id"].nunique()
    rows = []
    for university in sorted(pairs["university_id"].unique()):
        for year in years:
            count = int(yearly.get((university, str(year)), 0))
            if count or year in covered_years:  # zero only when the year was fully collected
                rows.append({"university_id": university, "publication_year": year, "works": count})
    countries = country_links.groupby("country_code")["work_id"].nunique().reset_index(name="works")
    countries = countries.sort_values(["works", "country_code"], ascending=[False, True])
    groups = statistics_merge(pairs, universities[["university_id", "university_group"]],
                              "university_id", "Year-linked pairs → university groups", join_audit)
    groups = groups.groupby("university_group")["work_id"].nunique()
    group_rows = [{"group": g, "works": int(groups.get(g, 0))} for g in ["Public", "National", "Private", "Unknown"]]
    return rows, countries.to_dict("records"), group_rows


def covered_years(ctx):
    run = latest_run(ctx.root, "openalex")
    return set(run["years"]) if run["status"] == "complete" else set()


def build_statistics(ctx):
    """Stage: yearly, country and group statistics."""
    join_audit = []
    yearly, countries, groups = compute_statistics(
        read_frame(ctx.interim("works.csv")), read_frame(ctx.interim("work_university.csv")),
        read_frame(ctx.interim("work_country.csv")), read_frame(ctx.interim("cleaned_universities.csv")),
        ctx.years(), covered_years(ctx), join_audit)
    write_csv(ctx.interim("university_yearly_stats.csv"), yearly, ["university_id", "publication_year", "works"])
    write_csv(ctx.interim("country_collaboration_stats.csv"), countries, ["country_code", "works"])
    write_csv(ctx.interim("university_group_stats.csv"), groups, ["group", "works"])
    report = ctx.report("integration_report.md")
    if report.is_file():
        heading = "## Statistics joins"
        body = report.read_text(encoding="utf-8").split(heading, 1)[0].rstrip()
        joins = markdown_table(["merge", "key", "join and cardinality", "input rows", "output rows", "matched", "unmatched"],
                               join_audit)
        write_text(report, f"{body}\n\n{heading}\n\n{joins}\n\n"
                           "A publication without a university link remains in works. Missing keys do not match; "
                           "the release validator checks foreign keys before publishing.\n")

