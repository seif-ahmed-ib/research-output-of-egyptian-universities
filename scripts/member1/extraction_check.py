"""Week 02 / File ingestion: reproduce the Egyptian organizations CSV in memory.

Run from repository root:
    python -m scripts.member1.extraction_check

Uses the existing, tested src.files functions. Does not replace any CSV.
"""

from pathlib import Path
from zipfile import ZipFile
import argparse

import pandas as pd

from src.files import iter_egyptian_ror_records, ror_record_to_row

COLUMNS = [
    "ror_id", "name_ar", "name_en", "aliases", "acronyms",
    "former_names", "country_code", "organization_type", "relationships", "raw_ref",
]


def check_extraction(zip_path: Path, csv_path: Path):
    with ZipFile(zip_path) as archive:
        json_members = [x for x in archive.namelist() if x.endswith(".json")]
    if len(json_members) != 1:
        raise ValueError("Expected exactly one ROR JSON member")

    rows = [
        ror_record_to_row(record, index, zip_path, json_members[0])
        for index, record in iter_egyptian_ror_records(zip_path)
    ]
    rebuilt = pd.DataFrame(rows, columns=COLUMNS).astype("string")
    saved = pd.read_csv(csv_path, dtype="string")

    if not rebuilt["ror_id"].is_unique or not saved["ror_id"].is_unique:
        raise ValueError("Duplicate ROR IDs in extraction")
    if list(saved.columns) != COLUMNS:
        raise ValueError("Unexpected extracted CSV columns")
    if len(rebuilt) != len(saved):
        raise ValueError("Extracted row count mismatch")

    rebuilt = rebuilt.sort_values("ror_id").reset_index(drop=True)
    saved = saved.sort_values("ror_id").reset_index(drop=True)
    if not rebuilt.equals(saved):
        raise ValueError("Extracted CSV differs from ROR snapshot, including raw locator")
    return len(saved), len(saved.columns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--zip", type=Path,
        default=Path("data/raw/ror/v2.16-2026-11-19-ror-data.zip"),
    )
    parser.add_argument(
        "--csv", type=Path,
        default=Path("data/interim/ror_egyptian_organizations.csv"),
    )
    args = parser.parse_args()
    count, columns = check_extraction(args.zip, args.csv)
    print("=== ROR EXTRACTION REPRODUCIBILITY ===")
    print("Rows:", count)
    print("Columns:", columns)
    print("All values compared after sorting by ROR ID: PASSED")
    print("No files modified")


if __name__ == "__main__":
    main()
