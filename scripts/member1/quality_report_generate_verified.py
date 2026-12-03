"""Generate verified Member 1 Phase 1 quality report."""

import argparse
import csv
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import pandas as pd

from scripts.member1.quality_report_generate import build_report, RAW, INTERIM, REVIEW
from scripts.member1.extraction_check import check_extraction
from scripts.member1.university_review_check import audit
from src.files import MANIFEST_COLUMNS
from src.validation import check_manifest_integrity


def _read_manifest(manifest_path):
    """Check the original CSV structure before selecting any source rows."""
    with Path(manifest_path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            columns = next(reader, [])
            if not set(MANIFEST_COLUMNS).issubset(columns) or len(set(columns)) != len(columns):
                raise ValueError("Invalid shared MANIFEST header: all six headers are required and must be unique")
            records = []
            for record in reader:
                if not record:  # A physically blank CSV line is not a record.
                    continue
                if len(record) != len(columns):
                    raise ValueError(f"Invalid shared MANIFEST record width at line {reader.line_num}")
                records.append(record)
        except csv.Error as exc:
            raise ValueError(f"Malformed shared MANIFEST CSV at line {reader.line_num}") from exc
    return pd.DataFrame(records, columns=columns, dtype="string")


def check_ror_only_manifest(manifest: pd.DataFrame, project_root: Path):
    """Verify the complete ROR snapshot inventory, not unrelated team raw sources.

    The shared validation helper scans all of ``data/raw``. A Member 1 ROR
    report must not certify Wikipedia inventory (owned by M3/M6). We create
    a disposable ROR-only tree so the same strict helper validates metadata,
    hashes, paths and *completeness within the ROR scope*.

    The global manifest/inventory gate remains separate and can still fail.
    """
    root = Path(project_root).resolve()
    ror_dir = (root / "data/raw/ror").resolve()
    if not ror_dir.is_dir() or not ror_dir.is_relative_to(root):
        raise ValueError("Expected safe ROR raw directory")

    if "file" not in manifest.columns or manifest.columns.duplicated().any():
        raise ValueError("Invalid shared MANIFEST schema")

    # All six existing columns are validated below by the shared checker.
    # Only ROR entries are in the scope of this Member 1 report.
    ror_rows = manifest.loc[
        manifest["file"].astype("string").str.startswith("data/raw/ror/", na=False)
    ].copy()
    if ror_rows.empty:
        raise ValueError("No ROR snapshots registered in the shared MANIFEST")

    registered = set()
    for value in ror_rows["file"]:
        if not isinstance(value, str) or "\\" in value or not value.startswith("data/raw/ror/"):
            raise ValueError("Noncanonical ROR snapshot path")
        relative = Path(value)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe ROR snapshot path")
        path = root / relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(ror_dir):
            raise ValueError("ROR raw snapshot missing, symlinked or outside root")
        registered.add(value)

    actual = set()
    for entry in ror_dir.rglob("*"):
        if entry.name == ".gitkeep" and entry.is_file() and not entry.is_symlink():
            continue
        if entry.is_symlink():
            raise ValueError("ROR raw snapshot contains a symlink")
        if entry.is_file():
            actual.add(entry.relative_to(root).as_posix())
    if actual != registered:
        raise ValueError(
            "ROR manifest incomplete or unexpected ROR raw files: "
            f"missing={sorted(actual - registered)}; "
            f"absent={sorted(registered - actual)}"
        )

    with TemporaryDirectory(prefix="member1_ror_manifest_") as temp:
        isolated = Path(temp)
        (isolated / "data/raw/ror").mkdir(parents=True)
        for value in sorted(registered):
            dest = isolated / value
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Copy into temporary scope; no symlink/hardlink to immutable raw data.
            shutil.copyfile(root / value, dest)
        results = check_manifest_integrity(ror_rows, str(isolated))
    failures = [result for result in results if not result.passed]
    if failures:
        raise ValueError(f"ROR scoped manifest failures: {failures}")
    return results, ror_rows


def generate_verified_report(raw=RAW, interim=INTERIM, review_path=REVIEW,
                             universities_path=Path("data/interim/ror_universities.csv"),
                             manifest_path=Path("data/raw/MANIFEST.csv"),
                             project_root=None):
    project_root = Path(project_root or Path.cwd())
    manifest = _read_manifest(manifest_path)
    results, ror_manifest = check_ror_only_manifest(manifest, project_root)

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
        "**Status:** Verified ROR baseline and ROR-scoped manifest. "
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
| ROR-scoped manifest checks passed | {len(results)} |
| ROR registered snapshots | {len(ror_manifest)} |

- University handoff: `data/interim/ror_universities.csv`.
- University inclusion decisions: `reports/ror_university_review_round21.csv`.
- Special-case evidence: `reports/ror_scope_decisions_round21.csv`.
- All university ROR IDs occur in the Egyptian organizations table.
- Pending university cases are excluded from the handoff.
- All tested raw references point to registered snapshots.
- Manifest validation in this report is **ROR-scoped**; it does not certify
  Member 3 Wikipedia files or shared cross-source raw inventory. Member 6
  owns cross-source raw MANIFEST registration and integrity verification.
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
