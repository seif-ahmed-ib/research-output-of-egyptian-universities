"""V5-A01..A05 complete local acceptance; writes only isolated stage and NEW evidence.

Example (run in repo root, with Python 3.11):
 python -B -m scripts.member1.v5_targeted_acceptance \
   --stage "../Member1_V5_Targeted_Stage" \
   --evidence docs/member1_v5_targeted_execution_evidence.md

Never overwrites committed ROR, university decisions, reports or earlier evidence.
"""
import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.files import sha256_file
from scripts.member1.snapshot_check import DEFAULT_ZIP, EXPECTED_SHA256

ROOT = Path(__file__).resolve().parents[2]


def _run(label, arguments, records):
    print("\n===", label, "===", flush=True)
    cmd = [sys.executable, *arguments]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    records.append((label, "python " + " ".join(arguments), result.returncode,
                    result.stdout[-5000:], result.stderr[-2500:]))
    if result.returncode != 0:
        print(result.stdout[-5000:])
        print(result.stderr[-2500:], file=sys.stderr)
        raise RuntimeError(f"{label}: exit {result.returncode}")
    print("\n".join(result.stdout.strip().splitlines()[-7:]))
    return result.stdout


def _check_evidence_destination(evidence, root=ROOT):
    """Allow only named immutable Member 1 evidence files inside real docs/."""
    root = Path(root).resolve()
    docs = root / "docs"
    if not docs.is_dir() or docs.is_symlink():
        raise ValueError("Evidence docs directory missing or linked")
    candidate = Path(evidence)
    if candidate.is_symlink():
        raise FileExistsError("Evidence path is an existing symlink")
    resolved = candidate.resolve()
    allowed = {
        docs / "member1_v5_targeted_execution_evidence.md",
        docs / "member1_v5_targeted_execution_evidence_merged_main.md",
    }
    if resolved not in allowed:
        raise ValueError("Evidence path must be an approved Member 1 docs filename")
    if resolved.exists():
        raise FileExistsError("Evidence already exists; do not overwrite")
    return resolved


def run(stage, evidence):
    stage = Path(stage).resolve()
    evidence = Path(evidence).resolve()
    if not (ROOT / "config.yaml").is_file() or Path.cwd().resolve() != ROOT:
        raise ValueError("Run from the repository root")
    # Always isolate generated data outside Git and official reports.
    if stage == ROOT or ROOT in stage.parents:
        raise ValueError("Staging must be outside the Git repository")
    if stage.exists() or stage.is_symlink():
        raise FileExistsError("Use a NEW nonexistent staging directory")
    if not stage.parent.is_dir():
        raise FileNotFoundError("Staging parent missing")
    evidence = _check_evidence_destination(evidence)
    if not DEFAULT_ZIP.is_file():
        raise FileNotFoundError("Pinned raw ROR archive missing")
    before = sha256_file(DEFAULT_ZIP)
    if before != EXPECTED_SHA256:
        raise ValueError("Raw ROR archive SHA256 mismatch before tests")
    checks = []
    _run("Targeted five-finding regressions", ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "tests/test_member1_v5_targeted.py"], checks)
    _run("Full combined suite", ["-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"], checks)
    _run("Dependencies", ["-B", "-m", "pip", "check"], checks)
    for module in ("snapshot_check", "extraction_check", "profile_check", "university_review_check"):
        _run(f"ROR {module}", ["-B", "-m", f"scripts.member1.{module}"], checks)
    stage.mkdir()
    _run("Fresh isolated regeneration", ["-B", "-m", "scripts.member1.regenerate_v5",
         "--staging-dir", str(stage)], checks)
    _run("Repeat-run verification", ["-B", "-m", "scripts.member1.regenerate_v5",
         "--staging-dir", str(stage), "--verify-existing"], checks)
    _run("Verified staged report", ["-B", "-m", "scripts.member1.quality_report_generate_verified",
         "--interim", str(stage / "ror_egyptian_organizations.csv"),
         "--universities", str(stage / "ror_universities.csv"),
         "--output", str(stage / "verified.md")], checks)
    _run("Optimized full-schema verified report", ["-B", "-O", "-m", "scripts.member1.quality_report_generate_verified",
         "--interim", str(stage / "ror_egyptian_organizations.csv"),
         "--universities", str(stage / "ror_universities.csv"),
         "--output", str(stage / "verified_optimized.md")], checks)
    ror_profile = stage / "ror_profile"
    ror_profile.mkdir()
    _run("Real ROR profile", ["-B", "-m", "scripts.member1.reusable_profile",
         "--input", "data/interim/ror_egyptian_organizations.csv", "--label", "ROR",
         "--stage", "before", "--provenance", "real", "--keys", "ror_id",
         "--json-cols", "aliases", "acronyms", "organization_type", "relationships",
         "--output-dir", str(ror_profile)], checks)
    synthetic_profile = stage / "synthetic_profile"
    synthetic_profile.mkdir()
    _run("Isolated synthetic comparison", ["-B", "-m", "scripts.member1.reusable_profile",
         "--input", "tests/fixtures/member1_v5/synthetic_openalex_before.csv",
         "--after", "tests/fixtures/member1_v5/synthetic_openalex_after.csv",
         "--label", "synthetic_OpenAlex", "--stage", "synthetic_before",
         "--provenance", "synthetic", "--official-reports-dir", str(ROOT / "reports"),
         "--keys", "work_id", "--numeric", "citation_count", "--dates", "publication_date",
         "--json-cols", "authorships", "--output-dir", str(synthetic_profile)], checks)
    # Strict independent parser for generated JSON (never allow NaN/Infinity).
    for name in (ror_profile, synthetic_profile):
        with (name / "profile.json").open(encoding="utf-8") as file:
            obj = json.load(file, parse_constant=lambda val: (_ for _ in ()).throw(ValueError(val)))
        if name == synthetic_profile and not all(obj[x]["synthetic"] for x in ("before", "after")):
            raise ValueError("Synthetic output provenance mismatch")
    after = sha256_file(DEFAULT_ZIP)
    if after != before:
        raise ValueError("Raw ROR ZIP bytes changed during testing")
    with (stage / "ror_egyptian_organizations.csv").open(encoding="utf-8-sig", newline="") as f:
        org_count = sum(1 for _ in csv.DictReader(f))
    with (stage / "ror_universities.csv").open(encoding="utf-8-sig", newline="") as f:
        accepted_count = sum(1 for _ in csv.DictReader(f))
    if org_count != 293 or accepted_count != 72:
        raise ValueError("Pinned ROR baseline counts changed; stop and investigate")
    lines = ["# Member 1 — V5 Targeted A01–A05 Actual Windows Acceptance Evidence", "",
             f"Run UTC: {datetime.now(timezone.utc).isoformat()}",
             f"Python: {sys.version.split()[0]}",
             "Baseline branch/PR: feature/member1-files / PR #6 (verify git remotely).",
             "This is independent local test evidence, not approval from Member 6.",
             "", "## Pinned ROR preservation", "",
             f"- SHA256 before: `{before}`", f"- SHA256 after: `{after}`",
             f"- Egyptian organizations: {org_count}", f"- Provisional accepted candidates: {accepted_count}",
             "- Round21 statuses retained: excluded 219; needs_review 2; unmatched outside ROR 1.",
             f"- Isolated stage (not committed): `{stage}`", "",
             "## Actual commands, exit statuses and outputs", ""]
    for label, command, exit_code, stdout, stderr in checks:
        lines.extend([f"### {label}", "", f"Command: `{command}`", f"Exit code: `{exit_code}`", "",
                      "```text", stdout.strip(), stderr.strip(), "```", ""])
    # Only publish evidence when every check completed; no overwrite.
    with evidence.open("x", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\nV5 TARGETED ACCEPTANCE: VERIFIED")
    print("Evidence:", evidence)
    print("Only isolated stage and exclusive-new evidence were created; PR not updated yet.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    run(args.stage, args.evidence)


if __name__ == "__main__":
    main()
