"""Week 01 / Discovery: audit university decisions, without changing them.

Run from repository root:
    python -m scripts.member1.university_review_check

Round 21 applies the scope rules; unresolved entity-specific evidence remains visible.
"""

from pathlib import Path
import argparse

from scripts.member1.extraction_check import COLUMNS as ROR_COLUMNS

import pandas as pd


def audit(organizations_path, review_path, accepted_draft_path):
    organizations = pd.read_csv(organizations_path, dtype="string")
    review = pd.read_csv(review_path, dtype="string")
    draft = pd.read_csv(accepted_draft_path, dtype="string")
    # pandas mangles duplicate headers (e.g. ror_id.1). An exact ordered
    # schema check rejects missing, extra, duplicate and renamed columns.
    if list(draft.columns) != list(ROR_COLUMNS):
        raise ValueError("Candidate schema must have exactly the canonical ten columns")

    if not all(dataset["ror_id"].is_unique for dataset in (organizations, review, draft)):
        raise ValueError("Duplicate university review IDs")
    if set(organizations["ror_id"]) != set(review["ror_id"]):
        raise ValueError("Review must cover every ROR organization")
    if not set(review["review_status"].unique()) <= {"accepted", "excluded", "needs_review"}:
        raise ValueError("Invalid review statuses")

    counts = review["review_status"].value_counts()
    expected_ids = set(review.loc[review["review_status"].eq("accepted"), "ror_id"])
    if set(draft["ror_id"]) != expected_ids or len(draft) != len(expected_ids):
        raise ValueError("Accepted candidate IDs differ from explicit decisions")

    source_rows = organizations.loc[
        organizations["ror_id"].isin(expected_ids), ROR_COLUMNS
    ].sort_values("ror_id").reset_index(drop=True)
    draft_rows = draft.sort_values("ror_id").reset_index(drop=True)
    if not source_rows.astype("string").equals(draft_rows.astype("string")):
        raise ValueError("Candidate data differs from authoritative extracted ROR rows")

    print("=== UNIVERSITY REVIEW AUDIT ===")
    print("All organizations:", len(organizations))
    print("Review status counts:\n", counts.to_string())
    print("Accepted university list agrees with source data: PASSED")
    print("Entity-specific reviews remain documented in the review CSV")
    print("No files modified")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--organizations", type=Path, default=Path(
        "data/interim/ror_egyptian_organizations.csv"))
    parser.add_argument("--review", type=Path, default=Path(
        "reports/ror_university_review_round21.csv"))
    parser.add_argument("--accepted-draft", type=Path, default=Path(
        "data/interim/ror_universities.csv"))
    args = parser.parse_args()
    audit(args.organizations, args.review, args.accepted_draft)


if __name__ == "__main__":
    main()
