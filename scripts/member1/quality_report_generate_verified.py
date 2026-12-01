"""Generate verified Member 1 Phase 1 quality report."""

import argparse
import json
from pathlib import Path

import pandas as pd

from scripts.member1.quality_report_generate import build_report, RAW, INTERIM, REVIEW
from scripts.member1.extraction_check import check_extraction
from scripts.member1.university_review_check import audit
from src.validation import check_manifest_integrity


def generate_verified_report(raw=RAW, interim=INTERIM, review_path=REVIEW,
                             universities_path=Path("data/interim/ror_universities.csv"),
                             manifest_path=Path("data/raw/MANIFEST.csv"),
                             project_root=None):
    project_root = Path(project_root or Path.cwd())
    manifest = pd.read_csv(manifest_path, dtype="string", keep_default_na=False)
    results = check_manifest_integrity(manifest, str(project_root))
    failures = [result for result in results if not result.passed]
    if failures:
        raise ValueError(f"Manifest failures: {failures}")

    # Compare every extracted row AND ZIP locator against the immutable ROR JSON.
    check_extraction(Path(raw), Path(interim))
    statuses = audit(Path(interim), Path(review_path), Path(universities_path))
    organizations = pd.read_csv(interim, dtype="string")
    universities = pd.read_csv(universities_path, dtype="string")
    review = pd.read_csv(review_path, dtype="string")

    if len(organizations) != len(review):
        raise ValueError("Incomplete ROR review")
    if len(universities) != int(statuses.get("accepted", 0)):
        raise ValueError("Accepted university count mismatch")
    accepted = set(review.loc[review["review_status"].eq("accepted"), "ror_id"])
    pending = set(review.loc[review["review_status"].eq("needs_review"), "ror_id"])
    if accepted & pending:
        raise ValueError("Pending records cannot be accepted")

    registered = {str(value).replace("\\", "/").removeprefix("./") for value in manifest["file"]}
    for dataset in (organizations, universities):
        for value in dataset["raw_ref"]:
            try:
                reference = json.loads(value)
            except (TypeError, ValueError) as exc:
                raise ValueError("Invalid raw reference") from exc
            if reference.get("file") not in registered:
                raise ValueError("Raw reference file not registered")

    report = build_report(raw=raw, interim=interim, review_path=review_path)

    old_status = (
        "**Status:** Draft ROR profiling. Scope rules are applied; "
        "entity-specific checks and downstream cleaning are pending."
    )

    new_status = (
        "**Status:** Verified ROR baseline and shared manifest. "
        "Round 21 has 2 entity-specific ROR reviews open; "
        "downstream cleaning is pending."
    )

    if report.count(old_status) != 1:
        raise ValueError("Unexpected quality report status template")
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
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--interim", type=Path, default=INTERIM)
    parser.add_argument("--review", type=Path, default=REVIEW)
    parser.add_argument("--universities", type=Path, default=Path("data/interim/ror_universities.csv"))
    parser.add_argument("--manifest", type=Path, default=Path("data/raw/MANIFEST.csv"))
    args = parser.parse_args()

    if not args.output.parent.is_dir():
        raise FileNotFoundError(args.output.parent)

    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)

    report, checks = generate_verified_report(
        raw=args.raw, interim=args.interim, review_path=args.review,
        universities_path=args.universities, manifest_path=args.manifest)

    with args.output.open("x", encoding="utf-8") as file:
        file.write(report)

    print("=== VERIFIED QUALITY REPORT ===")
    print("Created:", args.output)
    print("Manifest checks:", checks)
    print("Verified candidate counts appear in the generated report")
    print("Source datasets unchanged.")
    print("VERIFIED REPORT GENERATION: PASSED")


if __name__ == "__main__":
    main()
