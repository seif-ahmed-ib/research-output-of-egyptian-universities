"""Generate verified Member 1 Phase 1 quality report."""

import argparse
import json
from pathlib import Path

import pandas as pd

from scripts.member1.quality_report_generate import build_report
from src.validation import check_manifest_integrity


def generate_verified_report():
    manifest = pd.read_csv(
        "data/raw/MANIFEST.csv",
        dtype="string",
        keep_default_na=False,
    )

    organizations = pd.read_csv(
        "data/interim/ror_egyptian_organizations.csv",
        dtype="string",
    )

    universities = pd.read_csv(
        "data/interim/ror_universities.csv",
        dtype="string",
    )

    review = pd.read_csv(
        "reports/ror_university_review_round21.csv",
        dtype="string",
    )

    results = check_manifest_integrity(
        manifest,
        str(Path.cwd()),
    )

    failures = [result for result in results if not result.passed]
    if failures:
        raise AssertionError(f"Manifest failures: {failures}")

    statuses = review["review_status"].value_counts()

    assert len(organizations) == 293
    assert len(universities) == 72
    assert len(review) == 293

    assert statuses.get("accepted", 0) == 72
    assert statuses.get("excluded", 0) == 219
    assert statuses.get("needs_review", 0) == 2

    assert organizations["ror_id"].is_unique
    assert universities["ror_id"].is_unique
    assert review["ror_id"].is_unique

    accepted = set(
        review.loc[
            review["review_status"].eq("accepted"),
            "ror_id",
        ]
    )

    pending = set(
        review.loc[
            review["review_status"].eq("needs_review"),
            "ror_id",
        ]
    )

    assert set(universities["ror_id"]) == accepted
    assert not (accepted & pending)
    assert accepted.issubset(set(organizations["ror_id"]))

    def normalize_path(value):
        return str(value).replace("\\", "/").removeprefix("./")

    registered = {
        normalize_path(value)
        for value in manifest["file"]
    }

    for dataset in (organizations, universities):
        for value in dataset["raw_ref"]:
            reference = json.loads(value)
            assert normalize_path(reference["file"]) in registered

    report = build_report()

    old_status = (
        "**Status:** Draft ROR profiling. Scope rules are applied; "
        "entity-specific checks and downstream cleaning are pending."
    )

    new_status = (
        "**Status:** Verified ROR baseline and shared manifest. "
        "Round 21 has 2 entity-specific ROR reviews open; "
        "downstream cleaning is pending."
    )

    assert report.count(old_status) == 1
    report = report.replace(old_status, new_status)

    report += f"""

## Verified Phase 1 handoff

| Check | Result |
|---|---|
| Egyptian ROR organizations | {len(organizations)} |
| Accepted university candidates | {len(universities)} |
| Excluded organizations | {statuses['excluded']} |
| Pending entity-specific reviews | {statuses['needs_review']} |
| Shared manifest checks passed | {len(results)} |
| Manifest registered snapshots | {len(manifest)} |

- University handoff: `data/interim/ror_universities.csv`.
- University inclusion decisions: `reports/ror_university_review_round21.csv`.
- Special-case evidence: `reports/ror_scope_decisions_round21.csv`.
- All university ROR IDs occur in the Egyptian organizations table.
- Pending university cases are excluded from the handoff.
- All tested raw references point to registered snapshots.
- The ROR manifest retrieval timestamp is an explicitly
  documented filesystem estimate, not a verified download time.
- Round 21 applies the scope rules; Zewail City and El Asher University remain under specific evidence review.
- The research collection period is still unconfigured.
- After-cleaning metrics require outputs from the responsible members.

This report covers Member 1's Phase 1 work only.
It does not claim completion of publication extraction,
Wikipedia collection or final university matching.
"""

    return report, len(results)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if not args.output.parent.is_dir():
        raise FileNotFoundError(args.output.parent)

    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)

    report, checks = generate_verified_report()

    with args.output.open("x", encoding="utf-8") as file:
        file.write(report)

    print("=== VERIFIED QUALITY REPORT ===")
    print("Created:", args.output)
    print("Manifest checks:", checks)
    print("Accepted: 72 | Excluded: 219 | Pending: 2")
    print("Source datasets unchanged.")
    print("VERIFIED REPORT GENERATION: PASSED")


if __name__ == "__main__":
    main()
