"""Generate a new Member 1 ROR quality-report draft using actual local CSVs.

This does NOT edit reports/data_quality_report.md or any shared file.
Run from repository root:
    python -m scripts.member1.quality_report_generate \
        --output reports/data_quality_report_member1_regenerated.md
"""

import argparse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.files import sha256_file
from src.profiling import (
    profile_columns,
    profile_json_arrays,
    profile_dataset_structure,
    profile_organization_types,
)

RAW = Path("data/raw/ror/v2.16-2026-11-19-ror-data.zip")
INTERIM = Path("data/interim/ror_egyptian_organizations.csv")
REVIEW = Path("reports/ror_university_review_round21.csv")
FIGURE_NAMES = (
    "member1_ror_missingness_before_cleaning.png",
    "member1_ror_organization_types_before_cleaning.png",
)


def md_table(headers, rows):
    """Simple Markdown table (all data is sourced from CSV/profile output)."""
    output = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    output += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(output)


def build_report(raw=RAW, interim=INTERIM, review_path=REVIEW):
    df = pd.read_csv(interim, dtype="string")
    review = pd.read_csv(review_path, dtype="string")
    if not df["ror_id"].is_unique or not review["ror_id"].is_unique:
        raise ValueError("Duplicate ROR review IDs")
    if set(df["ror_id"]) != set(review["ror_id"]):
        raise ValueError("Review does not cover Egyptian ROR dataset")
    if review["review_status"].isna().any() or not review["review_status"].isin({"accepted", "excluded", "needs_review"}).all():
        raise ValueError("Invalid university review status")

    structure = profile_dataset_structure(df, key_column="ror_id")["summary"]
    missing = profile_columns(df)
    arrays = profile_json_arrays(df, [
        "aliases", "acronyms", "organization_type", "relationships"
    ])
    types = profile_organization_types(df)
    statuses = review["review_status"].value_counts()
    sha = sha256_file(raw)

    if any(structure[key] for key in [
        "duplicate_rows", "missing_key_count", "duplicate_key_count"
    ]):
        raise ValueError("Unresolved duplicate/missing key issue")

    if int(arrays["invalid_json_array"].sum() + arrays["missing"].sum()) != 0:
        raise ValueError("Missing or invalid required JSON arrays need review")
    if df["country_code"].isna().any() or not df["country_code"].eq("EG").fillna(False).all():
        raise ValueError("Missing or non-EG country codes")

    missing_rows = [
        (row.column, int(row.missing_count), f"{row.missing_pct:.2f}%")
        for row in missing.itertuples()
    ]
    array_rows = [
        (row.column, int(row.empty_array), int(row.nonempty_array), int(row.invalid_json_array))
        for row in arrays.itertuples()
    ]
    type_rows = [(key, int(value)) for key, value in types.items()]
    review_rows = [(key, int(statuses.get(key, 0))) for key in [
        "accepted", "excluded", "needs_review"
    ]]
    both_missing = int((df["name_ar"].isna() & df["name_en"].isna()).sum())
    updated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fig_lines = "\n".join(
        f"- [Member 1 figure](figures/{name}) — generated on local machine; "
        f"{'present' if (Path('reports/figures') / name).is_file() else 'not found'}"
        for name in FIGURE_NAMES
    )

    return f"""# Data Quality Report — Member 1 / Generated ROR baseline

**Generated (UTC):** {updated}
**Status:** Draft ROR profiling. Scope rules are applied; entity-specific checks and downstream cleaning are pending.

## Source

- ZIP: `{raw.as_posix()}`
- SHA256: `{sha}`
- Interim: `{interim.as_posix()}`
- Rows / columns: **{structure['row_count']} / {structure['column_count']}**
- Duplicate rows: **{structure['duplicate_rows']}**
- Missing / duplicate ROR IDs: **{structure['missing_key_count']} / {structure['duplicate_key_count']}**
- All ten interim columns are strings; numeric/date ranges are not applicable to this table.

## Missing values

{md_table(['Column', 'Missing count', 'Missing %'], missing_rows)}

**Missing both preferred languages:** {both_missing}. Preserve source aliases and unlabelled names; do not invent Arabic or English translations. `former_names` is not currently separately populated, so nulls do not establish that institutions lack historical names.

## Nested JSON arrays

{md_table(['Field', 'Empty []', 'Nonempty', 'Invalid'], array_rows)}

An empty `[]` array is **not** a null.

## Organization types (overlapping)

{md_table(['Type', 'Organizations'], type_rows)}

Types may overlap and **education is not synonymous with university**.

## Round 21 university-review decisions

{md_table(['Review status', 'Records'], review_rows)}

Input: `{review_path.as_posix()}`. Two entity-specific records remain under review in Round 21; scope rules have been applied, while identity or historical evidence remains pending. ROR-only excluded links are not treated as independently verified evidence.

## Figures

{fig_lines}

## Data quality interpretation and limitations

- Source has {len(df)} Egyptian ROR organizations; this is not a final work/publication dataset.
- The audit assesses parseability, identifiers, missingness, types and ROR mapping—not the legal status of each institution.
- No cleaned source from Members 2/3/4 was supplied, so **after-cleaning statistics are unavailable**.
- Hurghada University not matching this *local ROR snapshot* is a coverage issue to track, not a basis for inventing IDs.
- Preserve raw ZIP and collaborate on the team-owned `data/raw/MANIFEST.csv`; do not overwrite teammate contributions.

## Reproduction

Run from repository root: `python -m scripts.member1.snapshot_check`, `python -m scripts.member1.extraction_check`, `python -m scripts.member1.profile_check`, and `python -m scripts.member1.university_review_check`. Then rerun this generator to a **new** report filename.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New report path; must not exist")
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--interim", type=Path, default=INTERIM)
    parser.add_argument("--review", type=Path, default=REVIEW)
    args = parser.parse_args()
    if not args.output.parent.is_dir():
        parser.error(f"Destination folder does not exist: {args.output.parent}")
    content = build_report(args.raw, args.interim, args.review)
    try:
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
    except FileExistsError as exc:
        parser.error(f"Destination exists, no changes made: {exc.filename}")
    print("Generated new quality report:", args.output)
    print("Original report and shared data were not modified")


if __name__ == "__main__":
    main()
