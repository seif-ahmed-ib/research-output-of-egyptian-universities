"""V5 contract regressions: no shared outputs or raw snapshots modified."""
import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.files import (
    canonical_project_path, canonical_raw_ref, build_manifest_record,
    register_manifest_record, save_raw_snapshot_bytes, sha256_file,
)
from scripts.member1.profile_check import profile
from scripts.member1.regenerate_v5 import accepted_from_decisions, same_rows
from scripts.member1.reusable_profile import run as profile_run
from scripts.member1.quality_report_generate_verified import generate_verified_report

ROOT = Path(__file__).resolve().parents[1]


def test_canonical_path_relative_and_absolute(tmp_path):
    child = tmp_path / "data" / "raw" / "sample.zip"
    child.parent.mkdir(parents=True)
    child.write_bytes(b"original")
    assert canonical_project_path("data/raw/sample.zip", tmp_path, "data/raw") == "data/raw/sample.zip"
    assert canonical_project_path(child, tmp_path, "data/raw") == "data/raw/sample.zip"
    assert json.loads(canonical_raw_ref(child,"ror.json#/3","id",tmp_path))["locator"] == "ror.json#/3"


def test_reject_unsafe_paths(tmp_path):
    other = tmp_path.parent / "outside.zip"
    with pytest.raises(ValueError, match="outside"):
        canonical_project_path(other, tmp_path)
    with pytest.raises(ValueError, match="outside"):
        canonical_project_path("data/interim/not_raw.csv", tmp_path, "data/raw")
    with pytest.raises(ValueError):
        canonical_project_path("../outside.zip", tmp_path)


def test_manifest_atomic_append_reuse_and_conflict(tmp_path):
    root = tmp_path
    raw = root / "data/raw"
    raw.mkdir(parents=True)
    one = raw / "one.json"
    two = raw / "two.json"
    one.write_bytes(b"one")
    two.write_bytes(b"two")
    man = raw / "MANIFEST.csv"
    r1 = build_manifest_record(one,"https://example.org/one","2026-12-01T00:00:00+00:00",1,project_root=root)
    r2 = build_manifest_record(two,"https://example.org/two","2026-12-01T00:00:00+00:00",2,project_root=root)
    assert register_manifest_record(man, r1, root) is True
    original = man.read_bytes()
    r1_changed = {**r1, "source_url":"https://different.example.org", "notes":"changed"}
    assert register_manifest_record(man,r1_changed,root) is False
    assert man.read_bytes() == original
    assert register_manifest_record(man,r2,root) is True
    after = man.read_bytes()
    with pytest.raises(ValueError,match="Conflicting"):
        register_manifest_record(man,{**r1,"sha256":"1"*64},root)
    assert man.read_bytes() == after
    df = pd.read_csv(man)
    assert list(df.columns) == ["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]
    assert len(df) == 2


def test_reject_corrupt_manifest_without_modifying(tmp_path):
    root = tmp_path
    raw = root / "data/raw"
    raw.mkdir(parents=True)
    p = raw / "one.bin"
    p.write_bytes(b"safe")
    man = raw / "MANIFEST.csv"
    man.write_text("bad,header\nX,Y\n")
    previous = man.read_bytes()
    record = build_manifest_record(p,"https://example.org","2026-12-01T09:00:00Z",1,project_root=root)
    with pytest.raises(ValueError,match="header"):
        register_manifest_record(man,record,root)
    assert man.read_bytes() == previous


def test_safe_raw_snapshot_bytes(tmp_path):
    file = tmp_path / "sample.html"
    result = save_raw_snapshot_bytes(b"<title>synthetic</title>",file)
    assert result["created"] and result["retrieved_at_utc"]
    assert save_raw_snapshot_bytes(b"<title>synthetic</title>",file)["created"] is False
    with pytest.raises(ValueError,match="conflicting"):
        save_raw_snapshot_bytes(b"different",file)
    assert file.read_bytes() == b"<title>synthetic</title>"


def test_profile_reject_missing_country(tmp_path):
    df = pd.read_csv(ROOT / "data/interim/ror_egyptian_organizations.csv", dtype="string")
    df.loc[0,"country_code"] = pd.NA
    p = tmp_path / "bad.csv"
    df.to_csv(p,index=False)
    with pytest.raises(ValueError,match="country"):
        profile(p)


def test_profile_reject_missing_array_but_allows_empty(tmp_path):
    df = pd.read_csv(ROOT / "data/interim/ror_egyptian_organizations.csv", dtype="string")
    df.loc[0,"relationships"] = pd.NA
    p = tmp_path / "bad.csv"
    df.to_csv(p,index=False)
    with pytest.raises(ValueError,match="JSON"):
        profile(p)
    df.loc[0,"relationships"] = "[]"
    df.to_csv(p,index=False)
    profile(p)
    df.loc[0,"relationships"] = "not json"
    df.to_csv(p,index=False)
    with pytest.raises(ValueError,match="JSON"):
        profile(p)


def test_verified_report_rejects_corrupt_name_and_locator(tmp_path):
    orgs = pd.read_csv(ROOT / "data/interim/ror_egyptian_organizations.csv",dtype="string")
    original = tmp_path / "org.csv"
    uni = tmp_path / "uni.csv"
    pd.read_csv(ROOT / "data/interim/ror_universities.csv", dtype="string").to_csv(uni,index=False)
    orgs.loc[0, "name_en"] = "tampered institution name"
    orgs.to_csv(original,index=False)
    kwargs = dict(interim=original,universities_path=uni)
    with pytest.raises(ValueError,match="snapshot"):
        generate_verified_report(**kwargs)
    orgs = pd.read_csv(ROOT / "data/interim/ror_egyptian_organizations.csv",dtype="string")
    ref=json.loads(orgs.loc[0,"raw_ref"])
    ref["locator"] = ref["locator"].split("#/")[0] + "#/9999"
    orgs.loc[0,"raw_ref"] = json.dumps(ref)
    orgs.to_csv(original,index=False)
    with pytest.raises(ValueError,match="snapshot"):
        generate_verified_report(**kwargs)


def test_profile_cli_synthetic_before_after(tmp_path):
    before = tmp_path / "before.csv"
    after = tmp_path / "after.csv"
    df = pd.DataFrame({"id":["1","1","2"],"citation_count":["2","bad",None],"publication_date":["2026-01-01",None,"nonsense"],"relationships":["[]","[]",None]})
    df.to_csv(before,index=False)
    df.iloc[[0,2]].assign(relationships="[]").to_csv(after,index=False)
    out = tmp_path / "results"
    out.mkdir()
    result = profile_run(before,"synthetic OpenAlex","before",out,keys=["id"],numeric=["citation_count"],dates=["publication_date"],json_cols=["relationships"],after_csv=after)
    assert result["before"]["duplicate_keys"] == 1
    assert result["before"]["numeric"]["citation_count"]["invalid"] == 1
    assert result["before"]["dates"]["publication_date"]["invalid"] == 1
    assert result["after"]["row_count"] == 2
    assert (out / "profile.json").is_file()
    assert (out / "profile.md").is_file()
    assert (out / "columns.csv").is_file()
    with pytest.raises(ValueError,match="empty"):
        profile_run(before,"synthetic","before",out)


def test_profiler_rejects_missing_fields_and_empty_rows(tmp_path):
    p = tmp_path / "in.csv"
    p.write_text("id,citation\n",encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(ValueError,match="absent"):
        profile_run(p,"synthetic","before",out,keys=["missing"])
    result = profile_run(p,"synthetic","before",out,keys=["id"])
    assert result["before"]["row_count"] == 0


def test_optimizer_does_not_skip_bad_country(tmp_path):
    source = ROOT / "data/interim/ror_egyptian_organizations.csv"
    df = pd.read_csv(source,dtype="string")
    df.loc[0,"country_code"] = pd.NA
    bad = tmp_path / "bad.csv"
    df.to_csv(bad,index=False)
    run = subprocess.run([sys.executable,"-O","-m","scripts.member1.profile_check","--csv",str(bad)],
        cwd=ROOT, capture_output=True, text=True)
    assert run.returncode != 0
    assert "Structural checks: PASSED" not in run.stdout


def test_decision_input_rejects_unknown_ids():
    org = pd.DataFrame({"ror_id":["A"], **{c:["[]"] for c in ["aliases","acronyms","organization_type","relationships"]}, **{c:[None] for c in ["name_ar","name_en","former_names"]}, "country_code":["EG"], "raw_ref":["{}"]})
    review = pd.DataFrame({"ror_id":["B"],"review_status":["accepted"]})
    with pytest.raises(ValueError,match="every"):
        accepted_from_decisions(org,review)

@pytest.mark.skipif(sys.platform != "win32", reason="Drive-letter paths are validated on Windows")
def test_windows_absolute_path_normalization(tmp_path):
    child = tmp_path / "data" / "raw" / "archive.zip"
    child.parent.mkdir(parents=True)
    child.write_bytes(b"fake")
    windows_style = str(child).replace("/", "\\")
    assert canonical_project_path(windows_style, tmp_path, "data/raw") == "data/raw/archive.zip"


def test_optimized_verified_report_rejects_tampered_and_creates_no_report(tmp_path):
    df = pd.read_csv(ROOT / "data/interim/ror_egyptian_organizations.csv", dtype="string")
    df.loc[0,"name_en"] = "changed under python -O"
    forged = tmp_path / "forged.csv"
    df.to_csv(forged,index=False)
    out = tmp_path / "verified.md"
    run = subprocess.run([sys.executable, "-O", "-m", "scripts.member1.quality_report_generate_verified",
                          "--interim", str(forged), "--output", str(out)],
                         cwd=ROOT, capture_output=True, text=True)
    assert run.returncode != 0
    assert not out.exists()
    assert "VERIFIED REPORT GENERATION: PASSED" not in run.stdout


def test_unsupported_hardlink_is_actionable_and_no_output(tmp_path, monkeypatch):
    import errno
    import src.files as files
    def fail(*a,**k):
        raise OSError(errno.EPERM,"operation not supported")
    monkeypatch.setattr(files.os,"link",fail)
    p=tmp_path / "new_raw.bin"
    with pytest.raises(OSError,match="requires hard links"):
        files.save_raw_snapshot_bytes(b"synthetic",p)
    assert not p.exists()
