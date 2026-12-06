from __future__ import annotations

from datetime import datetime, timezone
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import pandas as pd
import pytest

from src import api, collect


def _openalex_record(**updates):
    record = {
        "id": "https://openalex.org/W1",
        "doi": "https://doi.org/10.1234/RAW.DOI",
        "display_name": "A real title",
        "publication_date": "2024-03-01",
        "publication_year": 2024,
        "type": "article",
        "authorships": [{
            "author": {"id": "https://openalex.org/A1", "display_name": "A. Author"},
            "institutions": [{
                "id": "https://openalex.org/I1",
                "ror": "https://ror.org/01",
                "display_name": "University One",
                "country_code": "EG",
            }],
            "raw_affiliation_strings": ["University One"],
        }],
        "countries_distinct": ["EG", "US"],
        "abstract_inverted_index": {"research": [0], "data": [1]},
        "cited_by_count": 0,
        "topics": [{"id": "T1", "display_name": "Topic"}],
        "primary_location": {"source": {"host_organization_name": "Publisher"}},
    }
    record.update(updates)
    return record


def _crossref_record(**updates):
    record = {
        "DOI": "10.1234/RAW.DOI",
        "title": ["Crossref title"],
        "published": {"date-parts": [[2024, 3]]},
        "type": "journal-article",
        "author": [{
            "given": "A.",
            "family": "Author",
            "affiliation": [{"name": "University One", "ROR": "https://ror.org/01"}],
        }],
        "is-referenced-by-count": 7,
        "subject": ["Medicine"],
        "publisher": "Crossref Publisher",
    }
    record.update(updates)
    return record


def test_openalex_extraction_preserves_nested_fields_and_zero_count():
    frame = collect.extract_openalex_items(
        [_openalex_record()], raw_file="data/raw/openalex/run/query/page.json"
    )
    assert list(frame.columns) == list(collect.EXTRACT_COLUMNS)
    assert len(frame) == 1
    assert frame.loc[0, "citation_count"] == 0
    assert frame["citation_count"].dtype.name == "Int64"
    institutions = json.loads(frame.loc[0, "institutions"])
    assert institutions[0]["author_id"].endswith("A1")
    assert institutions[0]["ror_id"] == "https://ror.org/01"
    assert json.loads(frame.loc[0, "countries"]) == ["EG", "US"]


def test_openalex_missing_optional_values_remain_missing_not_string_nan():
    record = _openalex_record(
        doi=None,
        display_name=None,
        title=None,
        publication_date=None,
        publication_year=None,
        cited_by_count=None,
        topics=None,
        abstract_inverted_index=None,
        primary_location=None,
    )
    frame = collect.extract_openalex_items([record], raw_file="data/raw/openalex/page.json")
    for column in ("doi", "title", "raw_date", "citation_count", "topics", "publisher"):
        assert pd.isna(frame.loc[0, column])


def test_openalex_raw_ref_distinguishes_repeated_occurrences():
    frame = collect.extract_openalex_items(
        [_openalex_record(), _openalex_record()], raw_file="data/raw/openalex/page.json"
    )
    refs = [json.loads(value) for value in frame["raw_ref"]]
    assert refs[0]["locator"] == "/results/0"
    assert refs[1]["locator"] == "/results/1"
    assert refs[0]["source_id"] == refs[1]["source_id"]


def test_crossref_extraction_handles_title_list_and_date_parts():
    frame = collect.extract_crossref_items(
        [_crossref_record()], raw_file="data/raw/crossref/page.json"
    )
    assert frame.loc[0, "title"] == "Crossref title"
    assert json.loads(frame.loc[0, "raw_date"])["published"]["date-parts"] == [[2024, 3]]
    assert frame.loc[0, "abstract_inverted_index"] is pd.NA or pd.isna(frame.loc[0, "abstract_inverted_index"])
    assert json.loads(frame.loc[0, "institutions"])[0]["ror_id"] == "https://ror.org/01"


def test_crossref_lookup_uses_message_locator():
    frame = collect.extract_crossref_items(
        [_crossref_record()], raw_file="data/raw/crossref/lookup.json", lookup=True
    )
    assert json.loads(frame.loc[0, "raw_ref"])["locator"] == "/message"


@pytest.mark.parametrize("value", [1.5, "7", True])
def test_numeric_boundary_rejects_non_integer_citation(value):
    with pytest.raises(ValueError, match="integer"):
        collect.extract_openalex_items(
            [_openalex_record(cited_by_count=value)], raw_file="data/raw/openalex/page.json"
        )


def test_extract_saved_openalex_snapshot_offline(tmp_path):
    root = tmp_path
    path = root / "data" / "raw" / "openalex" / "page.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"meta": {}, "results": [_openalex_record()]}), encoding="utf-8")
    frame = collect.extract_snapshot_file(path, source="openalex", project_root=root)
    assert len(frame) == 1
    assert json.loads(frame.loc[0, "raw_ref"])["file"] == "data/raw/openalex/page.json"


def test_extract_saved_crossref_list_and_lookup(tmp_path):
    root = tmp_path
    folder = root / "data" / "raw" / "crossref"
    folder.mkdir(parents=True)
    list_path = folder / "page.json"
    lookup_path = folder / "lookup.json"
    list_path.write_text(json.dumps({"message": {"items": [_crossref_record()]}}), encoding="utf-8")
    lookup_path.write_text(json.dumps({"message": _crossref_record()}), encoding="utf-8")
    assert json.loads(collect.extract_snapshot_file(list_path, source="crossref", project_root=root).loc[0, "raw_ref"])["locator"] == "/message/items/0"
    assert json.loads(collect.extract_snapshot_file(lookup_path, source="crossref", project_root=root).loc[0, "raw_ref"])["locator"] == "/message"


@pytest.mark.parametrize("source,payload", [
    ("openalex", {}),
    ("openalex", {"results": [1]}),
    ("crossref", {"message": []}),
])
def test_malformed_saved_snapshot_fails(tmp_path, source, payload):
    path = tmp_path / "page.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        collect.extract_snapshot_file(path, source=source, project_root=tmp_path)


@pytest.mark.parametrize("items", [None, {}, "bad"])
def test_crossref_list_envelope_does_not_become_fake_lookup(tmp_path, items):
    path = tmp_path / "page.json"
    path.write_text(json.dumps({"message": {"items": items}}), encoding="utf-8")
    with pytest.raises(ValueError, match="items"):
        collect.extract_snapshot_file(path, source="crossref", project_root=tmp_path)


@pytest.mark.parametrize("body", ['{"results":[],"results":[]}', '{"results":NaN}'])
def test_offline_json_is_strict(tmp_path, body):
    path = tmp_path / "page.json"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid saved JSON"):
        collect.extract_snapshot_file(path, source="openalex", project_root=tmp_path)


def test_offline_selection_preserves_original_locator(tmp_path):
    path = tmp_path / "data" / "raw" / "openalex" / "page.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"results": [_openalex_record(id=f"W{i}") for i in range(5)]}), encoding="utf-8")
    frame = collect.extract_snapshot_file(
        path, source="openalex", project_root=tmp_path, selected_indexes=[1, 4]
    )
    assert [json.loads(value)["locator"] for value in frame["raw_ref"]] == ["/results/1", "/results/4"]


def _page(content: bytes, items: list[dict]) -> api.ApiPage:
    metadata = api.ResponseMetadata(
        source="openalex",
        status_code=200,
        attempts=1,
        retrieved_at_utc="2026-12-05T10:00:00+00:00",
        safe_url="https://api.openalex.org/works?cursor=*",
        headers={},
        elapsed_seconds=0.1,
    )
    response = api.JsonResponse(data={"results": items}, content=content, metadata=metadata)
    return api.ApiPage(
        source="openalex",
        query_id="query_001",
        page_number=1,
        cursor="*",
        next_cursor=None,
        items=items,
        response=response,
        terminal=True,
        truncated=False,
    )


def test_snapshot_saves_exact_bytes_hash_and_manifest(tmp_path):
    root = tmp_path / "pilot"
    raw_dir = root / "data" / "raw" / "openalex" / "run" / "query_001"
    raw_dir.mkdir(parents=True)
    manifest = root / "data" / "raw" / "MANIFEST.csv"
    body = b'{"results":[{"id":"W1"}],"meta":{}}'
    evidence = collect.save_page_snapshot(
        _page(body, [{"id": "W1"}]),
        raw_dir / "page_0001.json",
        project_root=root,
        manifest_path=manifest,
        notes="pilot; pulled_rows=1",
    )
    assert evidence.path.read_bytes() == body
    assert evidence.rows == 1
    assert evidence.manifest_registered
    saved = pd.read_csv(manifest, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    assert saved.loc[0, "rows"] == "1"
    assert "api_key" not in saved.loc[0, "source_url"]


@pytest.mark.parametrize(
    "invalid_flag",
    [None, ("work", 1), ("work", 0), ("lookup", 1), ("lookup", 0),
     ("work", None), ("lookup", "false"), ("work", "missing")],
)
def test_full_page_manifest_count_and_bounded_offline_selection(tmp_path, invalid_flag):
    root = tmp_path / "pilot"
    raw_dir = root / "data" / "raw" / "openalex"
    raw_dir.mkdir(parents=True)
    items = [_openalex_record(id=f"W{i}") for i in range(5)]
    body = json.dumps({"results": items, "meta": {"next_cursor": "next"}}).encode("utf-8")
    page = replace(_page(body, items), selected_indexes=(0, 1), truncated=True)
    target = raw_dir / "page.json"
    manifest = root / "data" / "raw" / "MANIFEST.csv"
    evidence = collect.save_page_snapshot(page, target, project_root=root, manifest_path=manifest)
    extracted = collect.extract_snapshot_file(
        target, source="openalex", project_root=root, selected_indexes=page.selected_indexes
    )
    expected = root / "data" / "interim" / "pilot_extract.csv"
    expected.parent.mkdir(parents=True)
    collect.write_extract_csv(extracted, expected)
    assert evidence.rows == 5
    assert pd.read_csv(manifest).loc[0, "rows"] == 5
    assert len(extracted) == 2
    assert [json.loads(value)["locator"] for value in extracted["raw_ref"]] == ["/results/0", "/results/1"]
    lookup = collect.save_page_snapshot(
        _page(b'{"results":[],"meta":{}}', []), raw_dir / "lookup.json",
        project_root=root, manifest_path=manifest,
    )
    selection = root / "data" / "raw" / "selection.json"
    work_entry = {
        "file": evidence.file, "source": "openalex", "stream": "openalex_works",
        "sha256": evidence.sha256, "pulled": 5, "selected_indexes": [0, 1],
        "extract": True, "envelope": "openalex_list",
    }
    lookup_entry = {
        "file": lookup.file, "source": "openalex", "stream": "ror_lookup",
        "sha256": lookup.sha256, "pulled": 0, "selected_indexes": [],
        "extract": False, "envelope": "openalex_list",
    }
    inventory = {"version": 2, "files": [work_entry, lookup_entry]}
    if invalid_flag is not None:
        entry = {"work": work_entry, "lookup": lookup_entry}[invalid_flag[0]]
        if invalid_flag[1] == "missing":
            del entry["extract"]
        else:
            entry["extract"] = invalid_flag[1]
    selection.write_text(json.dumps(inventory), encoding="utf-8")
    output = root / "replayed.csv"
    command = [
        sys.executable, "-B", "-m", "src.collect",
        "--source", "openalex", "--selection-metadata", str(selection),
        "--manifest", str(manifest), "--stream", "openalex_works",
        "--output", str(output), "--project-root", str(root), "--overwrite",
    ]
    options = {"cwd": Path(__file__).resolve().parents[1], "capture_output": True, "text": True}
    if invalid_flag is not None:
        output.write_bytes(expected.read_bytes())
        completed = subprocess.run(command, **options)
        assert completed.returncode != 0
        assert "extract flag must be a JSON Boolean" in completed.stderr
        assert output.read_bytes() == expected.read_bytes()
        output.unlink()
        completed = subprocess.run(command, **options)
        assert completed.returncode != 0
        assert "extract flag must be a JSON Boolean" in completed.stderr
        assert not output.exists()
        return
    completed = subprocess.run(command, **options)
    assert completed.returncode == 0, completed.stderr
    replayed = pd.read_csv(output)
    assert len(replayed) == 2
    assert [json.loads(value)["locator"] for value in replayed["raw_ref"]] == ["/results/0", "/results/1"]
    assert output.read_bytes() == expected.read_bytes()
    work_entry["selected_indexes"] = []
    selection.write_text(json.dumps(inventory), encoding="utf-8")
    completed = subprocess.run(command, **options)
    assert completed.returncode == 0, completed.stderr
    assert list(pd.read_csv(output).columns) == list(collect.EXTRACT_COLUMNS)
    assert pd.read_csv(output).empty


@pytest.mark.parametrize(
    "mutation",
    ["bad_index", "unknown_path", "bad_hash", "unknown_stream", "bad_envelope", "bad_extract", "bad_source", "unknown_cli_stream"],
)
def test_selection_replay_metadata_failure_does_not_publish(tmp_path, mutation):
    root = tmp_path / "pilot"
    raw = root / "data" / "raw" / "openalex"
    raw.mkdir(parents=True)
    target = raw / "page.json"
    manifest = root / "data" / "raw" / "MANIFEST.csv"
    page = _page(b'{"results":[],"meta":{}}', [])
    evidence = collect.save_page_snapshot(page, target, project_root=root, manifest_path=manifest)
    item = {"file": evidence.file, "source": "openalex", "stream": "openalex_works",
            "sha256": evidence.sha256, "pulled": 0, "selected_indexes": [], "extract": True,
            "envelope": "openalex_list"}
    if mutation == "bad_index":
        item["selected_indexes"] = [0]
    elif mutation == "unknown_path":
        item["file"] = "data/raw/openalex/missing.json"
    else:
        if mutation == "bad_hash":
            item["sha256"] = "0" * 64
        elif mutation == "unknown_stream":
            item["stream"] = "typo"
        elif mutation == "bad_envelope":
            item["envelope"] = "crossref_lookup"
        elif mutation == "bad_extract":
            item["extract"] = False
        elif mutation == "bad_source":
            item["source"] = "crossref"
    selection = root / "data" / "raw" / "selection.json"
    selection.write_text(json.dumps({"version": 2, "files": [item]}), encoding="utf-8")
    output = root / "out.csv"
    output.write_bytes(b"sentinel-before-replay")
    requested_stream = "typo" if mutation == "unknown_cli_stream" else "openalex_works"
    completed = subprocess.run([
        sys.executable, "-B", "-m", "src.collect",
        "--source", "openalex", "--selection-metadata", str(selection),
        "--manifest", str(manifest), "--stream", requested_stream,
        "--output", str(output), "--project-root", str(root), "--overwrite",
    ], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, check=False)
    assert completed.returncode != 0
    assert "ValueError" in completed.stderr
    assert output.read_bytes() == b"sentinel-before-replay"


def test_snapshot_cache_reuse_keeps_original_manifest_time(tmp_path):
    root = tmp_path / "pilot"
    raw_dir = root / "data" / "raw" / "openalex"
    raw_dir.mkdir(parents=True)
    manifest = root / "data" / "raw" / "MANIFEST.csv"
    target = raw_dir / "page.json"
    page = _page(b'{"results":[],"meta":{}}', [])
    first = collect.save_page_snapshot(page, target, project_root=root, manifest_path=manifest)
    second = collect.save_page_snapshot(page, target, project_root=root, manifest_path=manifest)
    assert first.created and not second.created
    assert not second.manifest_registered
    assert second.retrieved_at_utc == first.retrieved_at_utc


def test_snapshot_outside_run_root_fails_before_write(tmp_path):
    root = tmp_path / "pilot"
    (root / "data" / "raw").mkdir(parents=True)
    outside = tmp_path / "outside.json"
    with pytest.raises(ValueError, match="outside|subtree|root"):
        collect.save_page_snapshot(_page(b"{}", []), outside, project_root=root)
    assert not outside.exists()


def test_malformed_manifest_fails_before_raw_write(tmp_path):
    root = tmp_path / "pilot"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    manifest = raw / "MANIFEST.csv"
    manifest.write_text("bad,header\n1,2\n", encoding="utf-8")
    target = raw / "new.json"
    before = manifest.read_bytes()
    with pytest.raises(ValueError, match="header"):
        collect.save_page_snapshot(_page(b"{}", []), target, project_root=root, manifest_path=manifest)
    assert not target.exists()
    assert manifest.read_bytes() == before


def test_manifest_directory_fails_before_raw_write(tmp_path):
    root = tmp_path / "pilot"
    raw = root / "data" / "raw"
    raw.mkdir(parents=True)
    manifest = raw / "MANIFEST.csv"
    manifest.mkdir()
    sentinel = manifest / "sentinel.txt"
    sentinel.write_bytes(b"keep")
    target = raw / "new.json"
    with pytest.raises(ValueError, match="regular file"):
        collect.save_page_snapshot(_page(b"{}", []), target, project_root=root, manifest_path=manifest)
    assert not target.exists()
    assert sentinel.read_bytes() == b"keep"


def test_write_extract_csv_is_create_only_by_default(tmp_path):
    frame = collect.extract_openalex_items([_openalex_record()], raw_file="data/raw/openalex/page.json")
    path = tmp_path / "out.csv"
    collect.write_extract_csv(frame, path)
    with pytest.raises(FileExistsError):
        collect.write_extract_csv(frame, path)
    collect.write_extract_csv(frame, path, overwrite=True)
    restored = pd.read_csv(path)
    assert len(restored) == 1
