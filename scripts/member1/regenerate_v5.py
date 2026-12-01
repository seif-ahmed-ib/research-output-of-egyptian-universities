"""V5 offline ROR regeneration into isolated staging, never official paths.

python -m scripts.member1.regenerate_v5 --staging-dir artifacts/member1_v5_staging
python -m scripts.member1.regenerate_v5 --staging-dir artifacts/member1_v5_staging --verify-existing
"""
import argparse
import io
from pathlib import Path

import pandas as pd

from src.files import export_egyptian_ror_csv, sha256_file
from scripts.member1.snapshot_check import DEFAULT_ZIP, EXPECTED_SHA256
from scripts.member1.university_review_check import audit

COLUMNS = ["ror_id", "name_ar", "name_en", "aliases", "acronyms", "former_names", "country_code", "organization_type", "relationships", "raw_ref"]
DEFAULT_DECISIONS = Path("reports/ror_university_review_round21.csv")


def accepted_from_decisions(organizations, decisions):
    if not organizations["ror_id"].is_unique or not decisions["ror_id"].is_unique:
        raise ValueError("Duplicate ROR decision IDs")
    if set(organizations["ror_id"]) != set(decisions["ror_id"]):
        raise ValueError("Review must cover every Egyptian ROR organization")
    allowed = {"accepted", "excluded", "needs_review"}
    if decisions["review_status"].isna().any() or not set(decisions["review_status"]).issubset(allowed):
        raise ValueError("Invalid review statuses")
    ids = set(decisions.loc[decisions["review_status"].eq("accepted"), "ror_id"])
    return organizations.loc[organizations["ror_id"].isin(ids), COLUMNS].copy()


def same_rows(left, right):
    if list(left.columns) != COLUMNS or list(right.columns) != COLUMNS:
        raise ValueError("Wrong ROR schema")
    if not left["ror_id"].is_unique or not right["ror_id"].is_unique:
        raise ValueError("Duplicate ROR keys")
    left = left.sort_values("ror_id").reset_index(drop=True).astype("string")
    right = right.sort_values("ror_id").reset_index(drop=True).astype("string")
    if not left.equals(right):
        raise ValueError("Staged regenerated output differs from canonical source")


def run(raw=DEFAULT_ZIP, decisions=DEFAULT_DECISIONS, staging_dir=None,
        expected_sha=EXPECTED_SHA256, verify_existing=False):
    if staging_dir is None:
        raise ValueError("Explicit isolated staging dir required")
    raw = Path(raw)
    decisions = Path(decisions)
    stage = Path(staging_dir)
    # Isolated outputs only: reject official directories and source path equality.
    project = Path.cwd().resolve()
    resolved = stage.resolve()
    raw_root = (project / "data/raw").resolve()
    interim_root = (project / "data/interim").resolve()
    if (resolved in {raw_root, interim_root, (project / "reports").resolve(), project}
            or raw_root in resolved.parents or interim_root in resolved.parents):
        raise ValueError("Refusing to write into official project output directories")
    if not stage.is_dir():
        raise FileNotFoundError("Create an empty staging directory explicitly")
    if not raw.is_file() or sha256_file(raw) != expected_sha:
        raise ValueError("Raw ROR SHA256 mismatch")
    org_path = stage / "ror_egyptian_organizations.csv"
    uni_path = stage / "ror_universities.csv"
    review = pd.read_csv(decisions, dtype="string")
    if verify_existing:
        if not org_path.is_file() or not uni_path.is_file():
            raise FileNotFoundError("Existing staged outputs not found")
        from scripts.member1.extraction_check import check_extraction
        count, _ = check_extraction(raw, org_path)
        audit(org_path, decisions, uni_path)
        originals = pd.read_csv("data/interim/ror_egyptian_organizations.csv", dtype="string")
        saved = pd.read_csv(org_path, dtype="string")
        same_rows(originals, saved)
        expected_universities = accepted_from_decisions(saved, review)
        same_rows(expected_universities, pd.read_csv(uni_path, dtype="string"))
    else:
        if org_path.exists() or uni_path.exists():
            raise FileExistsError("Staged outputs exist; use --verify-existing")
        # Archive is iterated offline; extraction code publishes exclusively.
        count = export_egyptian_ror_csv(raw, org_path, expected_sha)
        orgs = pd.read_csv(org_path, dtype="string")
        selected = accepted_from_decisions(orgs, review)
        buffer = io.StringIO()
        selected.to_csv(buffer, index=False)
        with uni_path.open("xb") as stream:
            stream.write(b"\xef\xbb\xbf" + buffer.getvalue().encode("utf-8"))
        audit(org_path, decisions, uni_path)
        originals = pd.read_csv("data/interim/ror_egyptian_organizations.csv", dtype="string")
        same_rows(originals, orgs)
        same_rows(pd.read_csv("data/interim/ror_universities.csv", dtype="string"), selected)
    if sha256_file(raw) != expected_sha:
        raise ValueError("Raw ZIP hash changed after run")
    print("V5 OFFLINE REGENERATION: PASSED")
    print("Mode:", "verify-existing" if verify_existing else "create")
    print("Raw SHA256 before/after:", expected_sha)
    print("Egyptian ROR rows:", count)
    print("Staged universities:", len(pd.read_csv(uni_path)))
    print("Staging:", stage)
    return org_path, uni_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging-dir", required=True, type=Path)
    parser.add_argument("--raw", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--decisions", type=Path, default=DEFAULT_DECISIONS)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    run(args.raw, args.decisions, args.staging_dir, verify_existing=args.verify_existing)

if __name__ == "__main__":
    main()
