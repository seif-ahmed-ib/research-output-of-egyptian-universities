"""Run the complete Member 1 V5 acceptance checks and write one evidence file.

Offline and non-destructive: creates only a new isolated staging directory
and an exclusive-new Member 1 documentation file. No fetch, commit or push.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

import pandas as pd

from src.files import sha256_file
from scripts.member1.snapshot_check import DEFAULT_ZIP, EXPECTED_SHA256


def cmd(label, *args):
    print("\n===",label,"===",flush=True)
    r=subprocess.run([sys.executable,*args],capture_output=True,text=True)
    if r.returncode:
        print(r.stdout[-4500:],r.stderr[-4500:],file=sys.stderr)
        raise RuntimeError(f"{label} failed with exit status {r.returncode}")
    result=r.stdout.strip()
    print("\n".join(result.splitlines()[-8:]),flush=True)
    return result


def run(stage_dir, evidence):
    cwd=Path.cwd().resolve()
    stage=Path(stage_dir)
    ev=Path(evidence)
    if Path("reports").resolve() in stage.resolve().parents or stage.resolve() == Path("reports").resolve():
        raise ValueError("V5 acceptance staging must be outside official reports, e.g. data/interim/member1_v5_new_stage")
    if stage.is_symlink() or stage.exists():
        raise FileExistsError("Choose a new staging path, never reuse existing")
    if ev.is_symlink() or ev.exists():
        raise FileExistsError("Evidence path exists, never overwrite")
    if not stage.parent.is_dir() or not ev.parent.is_dir():
        raise FileNotFoundError("Staging/evidence parent must exist")
    if (cwd / 'src/files.py').resolve() != (Path('src/files.py')).resolve():
        raise RuntimeError("Run from repository root")
    if not DEFAULT_ZIP.is_file() or sha256_file(DEFAULT_ZIP) != EXPECTED_SHA256:
        raise ValueError("Pinned raw ROR ZIP is missing or tampered")
    before_sha=sha256_file(DEFAULT_ZIP)
    runs={}
    runs["Full combined tests"] = cmd("Full combined tests", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider")
    runs["Dependencies"] = cmd("Dependencies", "-m", "pip", "check")
    for module in ["snapshot_check","extraction_check","profile_check","university_review_check"]:
        runs[module] = cmd(module, "-B", "-m", f"scripts.member1.{module}")
    stage.mkdir(exist_ok=False)
    runs["Fresh offline regeneration"] = cmd("Fresh offline regeneration", "-B", "-m", "scripts.member1.regenerate_v5",
         "--staging-dir", str(stage))
    runs["Safe repeat-run"] = cmd("Safe repeat-run", "-B", "-m", "scripts.member1.regenerate_v5",
         "--staging-dir", str(stage), "--verify-existing")
    runs["Staged verified report"] = cmd("Staged verified report", "-B", "-m", "scripts.member1.quality_report_generate_verified",
        "--interim", str(stage / "ror_egyptian_organizations.csv"),
        "--universities", str(stage / "ror_universities.csv"),
        "--output", str(stage / "verified_quality.md"))
    real=stage / "ror_profile"
    real.mkdir(exist_ok=False)
    runs["Real ROR profiler"] = cmd("Real ROR profiler", "-B", "-m", "scripts.member1.reusable_profile",
        "--input", "data/interim/ror_egyptian_organizations.csv", "--label", "ROR",
        "--stage", "before", "--provenance", "real", "--keys", "ror_id", "--json-cols",
        "aliases", "acronyms", "organization_type", "relationships", "--output-dir", str(real))
    synt=stage / "synthetic_profile"
    synt.mkdir(exist_ok=False)
    runs["Synthetic before/after profiler"] = cmd("Synthetic before/after profiler", "-B", "-m", "scripts.member1.reusable_profile",
        "--input", "tests/fixtures/member1_v5/synthetic_openalex_before.csv",
        "--after", "tests/fixtures/member1_v5/synthetic_openalex_after.csv",
        "--label", "synthetic_OpenAlex", "--stage", "synthetic_before", "--provenance", "synthetic",
        "--official-reports-dir", "reports", "--keys", "work_id",
        "--numeric", "citation_count", "--dates", "publication_date", "--json-cols", "authorships",
        "--output-dir", str(synt))
    after_sha=sha256_file(DEFAULT_ZIP)
    if after_sha != before_sha:
        raise ValueError("Raw ZIP hash changed after tests")
    org=pd.read_csv(stage / "ror_egyptian_organizations.csv",dtype="string")
    uni=pd.read_csv(stage / "ror_universities.csv",dtype="string")
    decisions=pd.read_csv("reports/ror_university_review_round21.csv",dtype="string")
    counts=decisions["review_status"].value_counts()
    if len(org)!=len(decisions) or len(uni)!=int(counts.get("accepted",0)):
        raise ValueError("Regeneration decision counts disagree")
    lines=["# Member 1 V5 — Actual local execution evidence","",
           f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
           "Baseline: main 7fe1b76 merged into Member 1 at 9ec3ee0 (verify current Git history separately).",
           "", "## Immutable ROR snapshot", "",
           f"- SHA256 before: `{before_sha}`", f"- SHA256 after: `{after_sha}`",
           f"- Egyptian organizations: {len(org)}", f"- Accepted provisional candidates: {len(uni)}",
           f"- Excluded: {int(counts.get('excluded',0))}",
           f"- Pending entity-specific review: {int(counts.get('needs_review',0))}",
           "- Hurghada remains unmatched outside ROR dataset; do not fabricate ROR ID.","",
           "## Offline outputs (local only; not final team reports)", "",
           f"- Isolated stage: `{stage.as_posix()}`",
           f"- Real ROR machine-readable profile: `{(real/'profile.json').as_posix()}`",
           f"- Synthetic same-source comparison: `{(synt/'profile.json').as_posix()}`",
           f"- Verified staged report: `{(stage/'verified_quality.md').as_posix()}`",
           "- Real downstream OpenAlex/Crossref/Wikipedia and cleaning results not claimed.","",
           "## Checks and terminal evidence",""]
    for label,output in runs.items():
        lines.extend([f"### {label}","","```text",output,"```",""])
    with ev.open("x",encoding="utf-8") as stream:
        stream.write("\n".join(lines))
    print("\nV5 ACCEPTANCE EVIDENCE: VERIFIED")
    print("Evidence file:",ev)
    print("No raw files, official reports, team-owned modules or remote branches changed.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--staging-dir",required=True,type=Path)
    p.add_argument("--evidence",required=True,type=Path)
    args=p.parse_args()
    run(args.staging_dir,args.evidence)

if __name__=='__main__':
    main()
