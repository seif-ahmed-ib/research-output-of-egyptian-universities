import pytest

from src.files import build_manifest_record, sha256_file


def test_build_manifest_record(tmp_path):
    file = tmp_path / "sample.csv"
    file.write_bytes(b"id,name\n1,Test\n")

    record = build_manifest_record(
        file_path=file,
        source_url="https://example.org/sample.csv",
        retrieved_at_utc="2026-11-29T15:48:14Z",
        rows=1,
        notes="Test data",
    )

    assert record["sha256"] == sha256_file(file)
    assert record["rows"] == 1
    assert record["source_url"] == "https://example.org/sample.csv"
    assert record["notes"] == "Test data"
    assert len(record) == 6


def test_manifest_missing_file(tmp_path):
    missing = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        build_manifest_record(
            missing, "https://example.org", "2026-11-29T00:00:00Z", 1
        )


def test_manifest_negative_rows(tmp_path):
    file = tmp_path / "sample.csv"
    file.write_bytes(b"test")

    with pytest.raises(ValueError):
        build_manifest_record(
            file, "https://example.org", "2026-11-29T00:00:00Z", -1
        )
