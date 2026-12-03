"""Isolation regression: M1 ROR verification must not falsely certify M3 raw inventory."""
import hashlib
from pathlib import Path

import pandas as pd
import pytest

from scripts.member1.quality_report_generate_verified import check_ror_only_manifest
from src.validation import check_manifest_integrity


def _fixture(tmp_path: Path):
    root = tmp_path / "project"
    raw = root / "data/raw/ror/pinned.zip"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b"ROR immutable snapshot fixture")
    wiki = root / "data/raw/wikipedia"
    wiki.mkdir()
    (wiki / "fixture.html").write_bytes(b"<table></table>")
    (wiki / "MANIFEST.csv").write_text("separate M3 manifest\n")
    manifest = pd.DataFrame([{
        "file": "data/raw/ror/pinned.zip",
        "source_url": "https://example.org/ror",
        "retrieved_at_utc": "2026-11-29T15:48:14+00:00",
        "sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        "rows": "2",
        "notes": "Fixture only",
    }], dtype="string")
    return root, raw, manifest


def test_m1_ror_integrity_passes_when_unregistered_m3_wikipedia_exists(tmp_path):
    root, raw, manifest = _fixture(tmp_path)
    before = raw.read_bytes()
    global_checks = check_manifest_integrity(manifest, str(root))
    assert any(check.name == "manifest_registered_files" and not check.passed for check in global_checks)
    results, used = check_ror_only_manifest(manifest, root)
    assert results and all(result.passed for result in results)
    assert len(used) == 1
    assert raw.read_bytes() == before


def test_m1_ror_integrity_rejects_tampered_ror_bytes(tmp_path):
    root, raw, manifest = _fixture(tmp_path)
    raw.write_bytes(b"different bytes")
    with pytest.raises(ValueError, match="ROR scoped manifest failures"):
        check_ror_only_manifest(manifest, root)


def test_m1_ror_integrity_rejects_unregistered_ror_snapshot(tmp_path):
    root, _, manifest = _fixture(tmp_path)
    (root / "data/raw/ror/extra.bin").write_bytes(b"unregistered")
    with pytest.raises(ValueError, match="ROR manifest incomplete"):
        check_ror_only_manifest(manifest, root)


def test_m1_ror_integrity_requires_registered_ror_entry(tmp_path):
    root, _, manifest = _fixture(tmp_path)
    with pytest.raises(ValueError, match="No ROR snapshots"):
        check_ror_only_manifest(manifest.iloc[0:0], root)



@pytest.mark.parametrize("defect", ["duplicate", "missing", "short", "long", "unclosed_quote"])
def test_r1_verified_report_rejects_original_manifest_structure(tmp_path, defect):
    import csv

    from scripts.member1.quality_report_generate_verified import generate_verified_report

    root, _, manifest = _fixture(tmp_path)
    path = root / "data/raw/MANIFEST.csv"
    header = manifest.columns.tolist()
    row = manifest.iloc[0].tolist()
    if defect == "duplicate":
        header.append("notes")
        row.append("second note")
    elif defect == "missing":
        header.pop()
        row.pop()
    elif defect == "short":
        row.pop()
    elif defect == "long":
        row.append("surplus")
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        if defect == "unclosed_quote":
            stream.write('"unfinished')
        else:
            writer.writerow(row)
    with pytest.raises(ValueError, match="shared MANIFEST"):
        generate_verified_report(manifest_path=path, project_root=root)


def test_r1_manifest_structure_accepts_bom_extra_fields_and_blank_optional_values(tmp_path):
    from scripts.member1.quality_report_generate_verified import _read_manifest

    path = tmp_path / "MANIFEST.csv"
    path.write_text(
        "file,source_url,retrieved_at_utc,sha256,rows,notes,extra\n"
        'data/raw/ror/example.zip,https://example.org/raw,2026-12-01T00:00:00Z,digest,,,"extra, value"\n',
        encoding="utf-8-sig",
    )
    manifest = _read_manifest(path)
    assert manifest.iloc[0][["rows", "notes", "extra"]].tolist() == ["", "", "extra, value"]
    assert manifest.dtypes.astype(str).tolist() == ["string"] * 7
