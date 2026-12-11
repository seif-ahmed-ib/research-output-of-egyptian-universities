"""Source profiling: data quality report and source evaluation, numbers from code (Member 1)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .common import markdown_table, read_frame, write_text  # noqa: E402
from .files import latest_run, read_manifest  # noqa: E402

MISSING = ["", "[]", "{}"]

TABLES = {
    "ROR (Egyptian organizations)": ("ror_egyptian_organizations.csv", "ror_id"),
    "Wikipedia universities": ("wikipedia_universities.csv", "name"),
    "OpenAlex (extracted)": ("openalex_works.csv", "source_id"),
    "Crossref (extracted)": ("crossref_works.csv", "source_id"),
    "OpenAlex (cleaned)": ("cleaned_openalex_works.csv", "source_id"),
    "Crossref (cleaned)": ("cleaned_crossref_works.csv", "source_id"),
}

SOURCES = [
    ("ror", "ROR data dump (Zenodo)", "High: community-run registry with persistent IDs",
     "JSON in a zip; nested names, locations and relationships",
     "Arabic names missing for some organizations; education type also covers non-universities",
     "High: versioned releases archived on Zenodo"),
    ("openalex", "OpenAlex works API", "Good: open index, automatic affiliation matching can be wrong",
     "Cursor-paged JSON; deeply nested; abstracts as word positions",
     "Dates may default to 1 January; lists truncated beyond 100 authors; affiliations missing",
     "Good: needs a free API key, usage-metered"),
    ("crossref", "Crossref REST API", "Good for DOI metadata, which publishers deposit themselves",
     "Cursor-paged JSON; dates as nested lists; JATS abstracts",
     "Affiliations and ROR IDs often absent; abstracts often absent",
     "High: DOI registration agency"),
    ("wikipedia", "Wikipedia list of universities in Egypt", "Moderate: crowd-edited",
     "HTML tables; group given by section heading",
     "Footnote markers, name variants, missing founding years",
     "Moderate: layout can change; one cached snapshot is used"),
]


def profile(frame, key):
    columns = []
    for name in frame.columns:
        missing = int(frame[name].isin(MISSING).sum())
        columns.append((name, missing, f"{100 * missing / max(len(frame), 1):.1f}",
                        int(frame.loc[~frame[name].isin(MISSING), name].nunique())))
    return {"rows": len(frame), "columns": len(frame.columns),
            "duplicate_keys": int(frame[key].duplicated().sum()), "table": columns}


def build_reports(ctx, synthetic=False):
    """Stage: reports/data_quality_report.md and reports/source_evaluation.md."""
    banner = ["**SYNTHETIC TEST DATA - not research results.**", ""] if synthetic else []
    lines = ["# Data quality report", "", *banner, "All numbers below are computed by `src/profiling.py`.", ""]
    for title, (file, key) in TABLES.items():
        frame = read_frame(ctx.interim(file))
        result = profile(frame, key)
        lines += [f"## {title}", "", f"Rows: {result['rows']}. Columns: {result['columns']}. "
                  f"Repeated `{key}` values: {result['duplicate_keys']}.", "",
                  markdown_table(["column", "missing", "missing %", "distinct"], result["table"]), ""]
        if "citation_count" in frame and len(frame):
            numbers = pd.to_numeric(frame["citation_count"], errors="coerce")
            invalid = int(((frame["citation_count"] != "") & (numbers.isna() | (numbers < 0))).sum())
            lines += [f"citation_count: min {numbers.min():.0f}, median {numbers.median():.0f}, max {numbers.max():.0f}, "
                      f"invalid values {invalid}.", ""]
    works = read_frame(ctx.interim("works.csv"))
    years = works["publication_year"].value_counts().sort_index()
    figure, axis = plt.subplots(figsize=(8, 4))
    if len(years):
        years.plot.bar(ax=axis, rot=0)
    axis.set(title="Accepted works per publication year", xlabel="Year", ylabel="Works (count)")
    figure.tight_layout()
    ctx.report("figures").mkdir(parents=True, exist_ok=True)
    figure.savefig(ctx.report("figures") / "quality_years.png", dpi=120, metadata={"Software": None})
    plt.close(figure)
    rejected = read_frame(ctx.rejected("rejected_works.csv"))
    dated = read_frame(ctx.rejected("rejected_integrated_works.csv"))
    reasons = pd.concat([rejected["reject_reason"].str.split(";").str[0], dated["reject_reason"]]).value_counts()
    lines += ["## Rejected records by reason", "", markdown_table(["reason", "rows"], reasons.items()), "",
              "## Publication years", "", markdown_table(["year", "works"], years.items()), "",
              "![years](figures/quality_years.png)", ""]
    write_text(ctx.report("data_quality_report.md"), "\n".join(lines))

    manifest = read_manifest(ctx.root)
    out = ["# Source evaluation", "", *banner]
    for source, title, reliability, readability, cleanliness, longevity in SOURCES:
        run = latest_run(ctx.root, source)
        entries = [m for m in manifest if m["file"] in set(run["files"])]
        out += [f"## {title}", "", f"- Link: {run.get('source_url', '')}",
                f"- Reliability: {reliability}", f"- Readability: {readability}",
                f"- Cleanliness (known defects): {cleanliness}", f"- Longevity: {longevity}",
                f"- This release: {len(entries)} raw files, {sum(int(m['rows']) for m in entries)} raw records, "
                f"run status **{run['status']}**, retrieved "
                f"{min((m['retrieved_at_utc'] for m in entries), default='n/a')}.", ""]
    out += ["## If a source stops working", "",
            "Use an equivalent source with the same kinds of defects (for example DOAJ or Semantic Scholar for works) "
            "and record the change here, as the course rules require.", ""]
    write_text(ctx.report("source_evaluation.md"), "\n".join(out))
