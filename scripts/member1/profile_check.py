"""Weeks 01/05 / Profiling: missingness, types, duplicates, JSON and invalid IDs.

Run from repository root:
    python -m scripts.member1.profile_check

Outputs computed statistics only. No cleaning or imputation is performed.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from src.profiling import (
    profile_columns,
    profile_json_arrays,
    profile_dataset_structure,
    profile_organization_types,
)

JSON_ARRAY_COLUMNS = ["aliases", "acronyms", "organization_type", "relationships"]


def profile(csv_path: Path):
    df = pd.read_csv(csv_path, dtype="string")
    structure = profile_dataset_structure(df, key_column="ror_id")
    missingness = profile_columns(df)
    arrays = profile_json_arrays(df, JSON_ARRAY_COLUMNS)
    types = profile_organization_types(df)

    bad_ids = int((~df["ror_id"].fillna("").str.fullmatch(
        r"https://ror\.org/[0-9a-z]{9}"
    )).sum())
    mismatched_refs = 0
    invalid_refs = 0
    for _, row in df.iterrows():
        try:
            ref = json.loads(row["raw_ref"])
            if not isinstance(ref, dict) or not all(
                isinstance(ref.get(field), str)
                for field in ("file", "locator", "source_id")
            ):
                invalid_refs += 1
            elif ref["source_id"] != row["ror_id"]:
                mismatched_refs += 1
        except (TypeError, ValueError):
            invalid_refs += 1

    both_missing = int((df["name_ar"].isna() & df["name_en"].isna()).sum())
    missing_json = int(arrays["invalid_json_array"].sum() + arrays["missing"].sum())

    print("=== ROR DATA QUALITY PROFILE ===")
    print("Dataset structure:", structure["summary"])
    print("\nMissingness (including former_names):\n", missingness.to_string(index=False))
    print("\nNested JSON arrays:\n", arrays.to_string(index=False))
    print("\nOrganization type counts (overlap allowed):\n", types.to_string())
    print("\nInvalid ROR ID formats:", bad_ids)
    print("Missing both preferred name columns:", both_missing)
    print("Invalid raw refs:", invalid_refs)
    print("Mismatched source IDs:", mismatched_refs)

    if any(structure["summary"][item] for item in
           ("missing_key_count", "duplicate_key_count", "duplicate_rows")):
        raise ValueError("Missing or duplicate ROR records")
    if df["country_code"].isna().any() or not df["country_code"].eq("EG").fillna(False).all():
        raise ValueError("Egyptian ROR data contains missing/non-EG country code")
    if any((bad_ids, missing_json, invalid_refs, mismatched_refs)):
        raise ValueError("Invalid ROR IDs, required JSON arrays, or raw references")
    print("\nStructural checks: PASSED; missing names are not fabricated")
    print("No files modified")
    return df, structure, missingness, arrays, types


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=Path(
        "data/interim/ror_egyptian_organizations.csv"
    ))
    args = parser.parse_args()
    profile(args.csv)


if __name__ == "__main__":
    main()
