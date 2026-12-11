"""The six required figures, drawn with pandas plotting, and their findings (Member 5)."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .common import read_frame, write_text  # noqa: E402

MISSING = ["", "[]", "{}"]
MISSING_COLUMNS = ["doi", "title", "raw_date", "work_type", "authorships", "institutions", "countries",
                   "abstract_inverted_index", "citation_count", "topics", "publisher"]


def save(ctx, figure, name, synthetic):
    if synthetic:
        figure.text(0.5, 0.5, "SYNTHETIC TEST DATA", ha="center", va="center", fontsize=34, color="red",
                    alpha=0.18, rotation=25)
    figure.tight_layout()
    path = ctx.report("figures") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=140, metadata={"Software": None})
    plt.close(figure)


def missing_share(frames):
    data = pd.concat(frames)
    return data[MISSING_COLUMNS].isin(MISSING).mean() * 100


def build_figures(ctx, synthetic=False):
    """Stage: figures 01-06 and reports/visualization_notes.md, all numbers from pipeline tables."""
    works = read_frame(ctx.interim("works.csv"))
    links = read_frame(ctx.interim("work_university.csv"))
    universities = read_frame(ctx.interim("cleaned_universities.csv"))
    names = dict(zip(universities["university_id"], universities["name_en"]))
    top_n = ctx.config["visualization"]["top_universities"]
    years = ctx.years()
    window = str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"
    notes = {}

    # 01: yearly works of the six largest universities (chosen once over the whole window)
    totals = links.groupby("university_id")["work_id"].nunique().reset_index(name="works")
    totals = totals.sort_values(["works", "university_id"], ascending=[False, True]).head(top_n)
    yearly = read_frame(ctx.interim("university_yearly_stats.csv")).astype({"publication_year": int, "works": int})
    table = yearly[yearly["university_id"].isin(totals["university_id"])].pivot(
        index="publication_year", columns="university_id", values="works")
    table = table.reindex(index=ctx.years(), columns=list(totals["university_id"])).rename(columns=names)
    figure, axis = plt.subplots(figsize=(10, 5.5))
    if not table.empty and table.notna().any().any():
        table.plot(ax=axis, marker="o")
        axis.set_xticks(ctx.years())
        axis.legend(fontsize=8, title="University")
    axis.set(title=f"01. Works per year, {len(totals)} largest universities ({window})",
             xlabel="Publication year", ylabel="Distinct works (count)")
    axis.set_ylim(bottom=0)
    save(ctx, figure, "01.png", synthetic)
    if len(totals):
        first = totals.iloc[0]
        notes["01"] = (f"{names[first['university_id']]} has the most works in {window} ({int(first['works'])}). "
                       + ("The single-year points compare institutions; a time trend cannot be inferred."
                          if len(years) == 1 else "A work shared by several universities counts once for each of them."))

    # 02: collaborating countries
    countries = read_frame(ctx.interim("country_collaboration_stats.csv")).astype({"works": int})
    top = countries.head(ctx.config["visualization"]["top_countries"])
    figure, axis = plt.subplots(figsize=(9, 6))
    if len(top):
        top.set_index("country_code")["works"].iloc[::-1].plot.barh(ax=axis)
    axis.set(title=f"02. Top {len(top)} collaborating countries ({window}, Egypt excluded)",
             xlabel="Distinct works (count)", ylabel="Country or territory (source code)")
    save(ctx, figure, "02.png", synthetic)
    if len(top):
        share = 100 * int(top.iloc[0]["works"]) / max(len(works), 1)
        notes["02"] = (f"{top.iloc[0]['country_code']} is the most frequent partner, on {int(top.iloc[0]['works'])} works "
                       f"({share:.1f}% of all {len(works)} works in the dataset).")

    # 03: university groups
    groups = read_frame(ctx.interim("university_group_stats.csv")).astype({"works": int})
    groups = groups.sort_values("works", ascending=False)
    figure, axis = plt.subplots(figsize=(8, 5))
    groups.set_index("group")["works"].plot.bar(ax=axis, rot=0)
    axis.set(title=f"03. Works by university group ({window})", xlabel="Group (from Wikipedia section)",
             ylabel="Distinct works (count)")
    save(ctx, figure, "03.png", synthetic)
    notes["03"] = (", ".join(f"{r.group}: {r.works}" for r in groups.itertuples()) +
                   ". A work with authors in two groups appears in both bars, so bars do not add up to the total.")

    # 04: missing values before and after cleaning (same columns, both sources together)
    before = missing_share([read_frame(ctx.interim(f"{s}_works.csv")) for s in ("openalex", "crossref")])
    after = missing_share([read_frame(ctx.interim(f"cleaned_{s}_works.csv")) for s in ("openalex", "crossref")])
    comparison = pd.DataFrame({"before cleaning": before, "after cleaning": after}).sort_values("before cleaning")
    figure, axis = plt.subplots(figsize=(9, 6))
    comparison.plot.barh(ax=axis)
    axis.set(title="04. Share of missing values per column (OpenAlex + Crossref records)",
             xlabel="Missing values (% of records)", ylabel="Column")
    save(ctx, figure, "04.png", synthetic)
    worst = comparison["after cleaning"].idxmax()
    notes["04"] = (f"'{worst}' is the least complete column after cleaning ({comparison['after cleaning'][worst]:.1f}% "
                   "missing). Cleaning does not fill source values it cannot verify.")

    # 05: the same numeric column from the same source, before and after
    raw = pd.to_numeric(read_frame(ctx.interim("openalex_works.csv"))["citation_count"], errors="coerce").dropna()
    clean = pd.to_numeric(read_frame(ctx.interim("cleaned_openalex_works.csv"))["citation_count"],
                          errors="coerce").dropna()
    figure, axis = plt.subplots(figsize=(8, 5))
    pd.concat([raw.reset_index(drop=True).rename("before cleaning"),
               clean.reset_index(drop=True).rename("after cleaning")], axis=1).plot.box(ax=axis)
    axis.set_yscale("symlog")
    axis.set_ylim(-0.5, max(raw.max() if len(raw) else 0, 1) * 2)
    axis.set(title="05. OpenAlex citation count before and after cleaning", xlabel="Stage",
             ylabel="Citations per record (symmetric log scale)")
    save(ctx, figure, "05.png", synthetic)
    if len(clean):
        same_distribution = raw.value_counts().sort_index().equals(clean.value_counts().sort_index())
        notes["05"] = (f"Median citations: {raw.median():g} before ({len(raw)} records) and {clean.median():g} after "
                       f"({len(clean)} records). " + ("The observed numeric distributions are identical."
                                                       if same_distribution else "The box plot compares recorded counts at both stages."))

    # 06: main merge result
    presence = works["source_presence"].value_counts().reindex(["both", "openalex_only", "crossref_only"], fill_value=0)
    presence = presence.sort_values(ascending=False)
    figure, axis = plt.subplots(figsize=(8, 5))
    presence.rename({"both": "Both", "openalex_only": "OpenAlex only", "crossref_only": "Crossref only"}).plot.bar(
        ax=axis, rot=0)
    axis.set(title="06. DOI merge of OpenAlex and Crossref (final works)", xlabel="Found in",
             ylabel="Works (count)")
    save(ctx, figure, "06.png", synthetic)
    notes["06"] = (", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in presence.items()) +
                   ". Crossref was queried by affiliation ROR and by a bounded DOI lookup, so this is not full coverage.")

    lines = ["# Visualization notes", ""]
    if synthetic:
        lines += ["**SYNTHETIC TEST DATA - not research results.**", ""]
    for number in ["01", "02", "03", "04", "05", "06"]:
        lines += [f"## Figure {number}", "", f"![{number}](figures/{number}.png)", "",
                  notes.get(number, "No data in this run, so there is no finding."), ""]
    write_text(ctx.report("visualization_notes.md"), "\n".join(lines))
    return notes

