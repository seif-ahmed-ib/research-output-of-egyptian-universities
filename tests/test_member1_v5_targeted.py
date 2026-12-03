"""Focused independent V5-A01..A05 regressions; test only isolated fixtures."""
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from src.files import (MANIFEST_COLUMNS, canonical_raw_ref,
                       build_manifest_record, register_manifest_record,
                       sha256_file)
from scripts.member1.university_review_check import audit
from scripts.member1.reusable_profile import run as profile_run

ROOT = Path(__file__).resolve().parents[1]


def _manifest_fixture(root):
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    for name in ("one.html", "two.html"):
        (raw / name).write_bytes(name.encode())
    records = [build_manifest_record(raw / name, "https://example.org/" + name,
                                    "2026-12-01T09:00:00+00:00", 2,
                                    project_root=root)
               for name in ("one.html", "two.html")]
    return raw / "MANIFEST.csv", records


def _write_manifest(manifest, rows):
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize("field,value", [
    ("retrieved_at_utc", "invalid"), ("retrieved_at_utc", "2026-12-01T09:00:00"),
    ("sha256", "bad"), ("rows", "1.2"), ("file", "../../evil.html"),
    ("file", "./data/raw/one.html"), ("source_url", ""),
])
@pytest.mark.parametrize("reuse", [False, True])
def test_a01_reject_any_malformed_existing_row_without_writes(tmp_path, field, value, reuse):
    man, records = _manifest_fixture(tmp_path)
    corrupt = {**records[0], field: value}
    _write_manifest(man, [corrupt])
    original = man.read_bytes()
    raw_sha = sha256_file(tmp_path / "data/raw/one.html")
    with pytest.raises(ValueError):
        register_manifest_record(man, records[0 if reuse else 1], tmp_path)
    assert man.read_bytes() == original
    assert sha256_file(tmp_path / "data/raw/one.html") == raw_sha


def test_a01_duplicate_and_incompatible_existing_hash_never_write(tmp_path):
    man, records = _manifest_fixture(tmp_path)
    for contents in ([records[0], records[0]],
                     [{**records[0], "sha256": "0" * 64}]):
        _write_manifest(man, contents)
        original = man.read_bytes()
        with pytest.raises(ValueError):
            register_manifest_record(man, records[1], tmp_path)
        assert man.read_bytes() == original


def test_a01_valid_append_and_reuse_preserve_metadata(tmp_path):
    man, records = _manifest_fixture(tmp_path)
    assert register_manifest_record(man, records[0], tmp_path)
    preserved = man.read_bytes()
    altered_metadata = {**records[0], "retrieved_at_utc": "2026-12-02T09:00:00Z", "notes": "different"}
    assert register_manifest_record(man, altered_metadata, tmp_path) is False
    assert man.read_bytes() == preserved
    assert register_manifest_record(man, records[1], tmp_path) is True
    with pytest.raises(ValueError, match="Conflicting"):
        register_manifest_record(man, {**records[1], "sha256": "1"*64}, tmp_path)


def test_a01_pinned_existing_manifest_valid():
    man = ROOT / "data/raw/MANIFEST.csv"
    with man.open(encoding="utf-8-sig", newline="") as stream:
        existing = list(csv.DictReader(stream))
    assert existing
    # A same-path registration must validate the full current manifest and
    # preserve bytes, rather than rewriting the historic retrieval estimate.
    before = man.read_bytes()
    assert register_manifest_record(man, existing[0], ROOT) is False
    assert man.read_bytes() == before


def test_a02_html_raw_ref_and_stable_zip_identity(tmp_path):
    html = tmp_path / "data/raw/wikipedia/cached.html"
    html.parent.mkdir(parents=True)
    html.write_text("<table><tr><td>University</td></tr></table>")
    expected = {"file":"data/raw/wikipedia/cached.html","locator":"table1/row1"}
    ref = canonical_raw_ref(html, "table1/row1", project_root=tmp_path)
    assert json.loads(ref) == expected
    assert ref == json.dumps(expected, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert ref == canonical_raw_ref("data/raw/wikipedia/cached.html", "table1/row1", project_root=tmp_path)
    ror = json.loads(canonical_raw_ref("data/raw/ror/dataset.zip", "ror.json#/42", "id", tmp_path))
    assert ror == {"file":"data/raw/ror/dataset.zip","locator":"ror.json#/42","source_id":"id"}


@pytest.mark.parametrize("bad", ["table0/row1", "table1/row0", "table1/rowX",
                                  "table1/row1/evil", "ror.json#/-1", "ror.json#/1/child", "../evil.json#/1"])
def test_a02_invalid_locators_rejected(tmp_path, bad):
    with pytest.raises(ValueError, match="locator"):
        canonical_raw_ref("data/raw/test.html", bad, project_root=tmp_path)
    with pytest.raises(ValueError, match="outside"):
        canonical_raw_ref(tmp_path.parent / "elsewhere.html", "table1/row1", project_root=tmp_path)


def _candidate_fixture(tmp_path):
    org = ROOT / "data/interim/ror_egyptian_organizations.csv"
    review = ROOT / "reports/ror_university_review_round21.csv"
    candidate = pd.read_csv(ROOT / "data/interim/ror_universities.csv", dtype="string")
    return org, review, candidate


@pytest.mark.parametrize("mutation", ["two_columns", "missing_one", "extra", "duplicate_header"])
def test_a03_reject_incomplete_candidate_schema(tmp_path, mutation):
    org, review, df = _candidate_fixture(tmp_path)
    candidate = tmp_path / "candidate.csv"
    if mutation == "two_columns":
        df = df[["ror_id", "raw_ref"]]
    elif mutation == "missing_one":
        df = df.drop(columns=["name_en"])
    elif mutation == "extra":
        df["unknown_column"] = "value"
    if mutation == "duplicate_header":
        df.to_csv(candidate, index=False)
        header = candidate.read_text(encoding="utf-8").splitlines()
        header[0] += ",ror_id"
        candidate.write_text("\n".join(header) + "\n", encoding="utf-8")
    else:
        df.to_csv(candidate, index=False)
    with pytest.raises(ValueError, match="schema"):
        audit(org, review, candidate)


def test_a03_optimized_report_two_columns_produces_no_output(tmp_path):
    df = pd.read_csv(ROOT / "data/interim/ror_universities.csv", dtype="string")
    bad = tmp_path / "two_cols.csv"
    df[["ror_id","raw_ref"]].to_csv(bad,index=False)
    destination = tmp_path / "verified.md"
    result = subprocess.run([sys.executable, "-O", "-m", "scripts.member1.quality_report_generate_verified",
                             "--universities", str(bad), "--output", str(destination)],
                            cwd=ROOT, capture_output=True, text=True)
    assert result.returncode != 0
    assert not destination.exists()
    assert "VERIFIED REPORT GENERATION: PASSED" not in result.stdout


def test_a04_strict_numeric_and_mixed_dates(tmp_path):
    source = tmp_path / "numbers.csv"
    source.write_text("id,amount,when\na,inf,2020-01-02\nb,10,2020-02-10T10:00:00Z\nc,,\n")
    output = tmp_path / "out"
    output.mkdir()
    result = profile_run(source,"edge","before",output,keys=["id"],numeric=["amount"],dates=["when"],provenance="real")
    number = result["before"]["numeric"]["amount"]
    assert (number["invalid"], number["count"], number["min"], number["max"]) == (1, 1, 10, 10)
    dates = result["before"]["dates"]["when"]
    assert (dates["invalid"], dates["count"]) == (0, 2)
    assert dates["min_utc"].startswith("2020-01-02T00:00:00")
    assert dates["max_utc"].startswith("2020-02-10T10:00:00")
    json.loads((output/"profile.json").read_text(), parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite")))


def test_a04_only_nonfinite_excluded_and_null_ranges(tmp_path):
    input_csv = tmp_path / "nonfinite.csv"
    input_csv.write_text("id,n\na,NaN\nb,-inf\nc,\n")
    out = tmp_path / "out"
    out.mkdir()
    prof = profile_run(input_csv,"edge","before",out,numeric=["n"],provenance="real")["before"]["numeric"]["n"]
    assert prof["invalid"] >= 1 and prof["count"] == 0
    assert prof["min"] is None and prof["max"] is None and prof["mean"] is None
    assert json.loads((out/"profile.json").read_text(), parse_constant=lambda val: (_ for _ in ()).throw(ValueError(val)))


def test_a05_run_level_provenance_identical_for_comparison(tmp_path):
    before = tmp_path / "before.csv"
    after = tmp_path / "after.csv"
    before.write_text("id,v\na,1\n")
    after.write_text("id,v\na,2\n")
    out = tmp_path / "out";out.mkdir()
    profile = profile_run(before,"edge","synthetic_before",out,after_csv=after,
                          provenance="synthetic",official_reports_dir=tmp_path/"official")
    assert profile["before"]["synthetic"] and profile["after"]["synthetic"]
    assert profile["comparison"]["synthetic"]
    assert "Provenance: synthetic" in (out/"profile.md").read_text()
    strict = json.loads((out/"profile.json").read_text())
    assert strict["before"]["synthetic"] == strict["after"]["synthetic"] == True


def test_a05_synthetic_cannot_write_official_subfolder_or_alias(tmp_path):
    input_csv = tmp_path / "input.csv";input_csv.write_text("id,v\na,1\n")
    official = tmp_path / "official";official.mkdir()
    nested = official/"synthetic";nested.mkdir()
    sentinel = official/"do_not_change.txt";sentinel.write_bytes(b"KEEP ME")
    before = sentinel.read_bytes()
    for path in [nested, official/".."/"official"/"synthetic"]:
        with pytest.raises(ValueError, match="protected official"):
            profile_run(input_csv,"synthetic","before",path,provenance="synthetic",official_reports_dir=official)
    assert sentinel.read_bytes() == before
    assert list(nested.iterdir()) == []


def test_a05_invalid_mode_and_mislabel_rejected(tmp_path):
    source=tmp_path/"in.csv";source.write_text("id\na\n")
    out=tmp_path/"out";out.mkdir()
    for mode in ["other", "", "Synthetic"]:
        with pytest.raises(ValueError, match="Provenance"):
            profile_run(source,"edge","before",out,provenance=mode)
    with pytest.raises(ValueError, match="conflicts"):
        profile_run(source,"synthetic","before",out,provenance="real")
    assert not list(out.iterdir())


def test_a03_optimized_complete_candidate_succeeds(tmp_path):
    good = ROOT / "data/interim/ror_universities.csv"
    destination = tmp_path / "verified_optimized.md"
    command = [sys.executable, "-O", "-m", "scripts.member1.quality_report_generate_verified",
               "--universities", str(good), "--output", str(destination)]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert destination.is_file()
    assert "VERIFIED REPORT GENERATION: PASSED" in result.stdout


def test_a05_configured_root_protected_even_when_override_differs(tmp_path):
    source = tmp_path / "input.csv"
    source.write_text("id\na\n")
    # The actual configured reports root must remain protected even when a
    # caller passes an unrelated extra protected directory.
    configured_root = ROOT / "reports"
    target = configured_root / "member1_test_should_never_exist"
    # No mkdir and no writing; the boundary check must happen first.
    with pytest.raises(ValueError, match="protected official"):
        profile_run(source,"synthetic","before",target,
                    provenance="synthetic",official_reports_dir=tmp_path)
    assert not target.exists()



@pytest.mark.parametrize("reuse", [False, True])
def test_r1_rejects_non_utc_existing_timestamp_before_registration(tmp_path, reuse):
    import hashlib
    from src.files import MANIFEST_COLUMNS, register_manifest_record

    def record(relative, timestamp, body):
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        return dict(file=relative, source_url="https://example.org/data",
                    retrieved_at_utc=timestamp, sha256=hashlib.sha256(body).hexdigest(),
                    rows="", notes="original metadata")

    ror = record("data/raw/ror/base.zip", "2026-11-29T15:48:14Z", b"ror")
    wiki = record("data/raw/wikipedia/base.html", "2026-12-01T20:34:47+02:00", b"wiki")
    incoming = record("data/raw/wikipedia/new.html", "2026-12-01T20:34:47+02:00", b"new")
    manifest = tmp_path / "data/raw/MANIFEST.csv"
    pd.DataFrame([ror, wiki], columns=MANIFEST_COLUMNS).to_csv(manifest, index=False)
    before = manifest.read_bytes()
    with pytest.raises(ValueError, match="explicit UTC"):
        register_manifest_record(manifest, ror if reuse else incoming, tmp_path)
    assert manifest.read_bytes() == before
    assert [(tmp_path / row["file"]).read_bytes() for row in (ror, wiki, incoming)] == [
        b"ror", b"wiki", b"new",
    ]

    pd.DataFrame([ror], columns=MANIFEST_COLUMNS).to_csv(manifest, index=False)
    assert register_manifest_record(manifest, incoming, tmp_path)
    saved = pd.read_csv(manifest, dtype=str, keep_default_na=False)
    assert saved["retrieved_at_utc"].tolist() == ["2026-11-29T15:48:14Z", "2026-12-01T18:34:47+00:00"]
    assert saved["notes"].tolist() == ["original metadata", "original metadata"]
    after = manifest.read_bytes()
    assert register_manifest_record(manifest, incoming, tmp_path) is False
    assert manifest.read_bytes() == after


@pytest.mark.parametrize("path", [
    "C:same-drive.html", "Z:drive-relative.html",
    "data/raw/../raw/wikipedia/demo.html",
    r"data\raw\..\raw\wikipedia\demo.html",
    "../outside.html", r"\\server\share\outside.html",
])
def test_r1_raw_ref_rejects_unsafe_path_syntax(tmp_path, path):
    from src.files import canonical_raw_ref

    with pytest.raises(ValueError):
        canonical_raw_ref(path, "table1/row1", project_root=tmp_path)
    relative = "data/raw/wikipedia/demo.html"
    assert canonical_raw_ref(relative, "table1/row1", project_root=tmp_path) == (
        canonical_raw_ref(tmp_path / relative, "table1/row1", project_root=tmp_path)
    )
