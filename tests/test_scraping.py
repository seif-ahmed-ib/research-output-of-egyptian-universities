"""Scraper tests: synthetic HTML fixtures and mocked HTTP only (no live Wikipedia, no real data writes)."""
from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
import requests

from src import scraping as S
from src.output_guard import OutputGuardError, write_synthetic_csv
from src.raw_ref import parse_raw_ref

REL = "data/raw/wikipedia/list_of_universities_in_egypt__20260101T000000Z.html"
CONTACT = "synthetic.tester@example.org"

FIXTURE = """<html><body><div class="mw-parser-output">
<h2><span>Public universities</span></h2>
<table class="wikitable"><tr><th>University</th><th>Established</th></tr>
<tr><td><a href="/wiki/Cairo_University">Cairo University</a><sup>[1]</sup></td><td>1908</td></tr>
<tr><td>Ain Shams University</td><td>1950</td></tr>
<tr><td>Helwan University</td><td></td></tr>
</table>
<h2><span>Private universities</span></h2>
<h3>Cairo</h3>
<table class="wikitable"><tr><th>Name</th><th>Year founded</th></tr>
<tr><td>Misr International University</td><td>1996</td></tr>
<tr><td>Future University</td><td>1975&ndash;1990</td></tr>
</table>
<h3>Giza</h3>
<ul><li>Badr University (2005)</li></ul>
<h2><span>National universities</span></h2>
<table class="wikitable"><tr><th>University</th><th>Established</th></tr>
<tr><td>Egyptian E-learning University</td><td>2011</td></tr>
</table>
<h2><span>References</span></h2>
<ul><li>Some reference 2001</li></ul>
</div></body></html>"""


def parse(html: str, rel: str = REL) -> tuple[pd.DataFrame, S.ParseReport]:
    return S.parse_snapshot(html.encode("utf-8"), rel_path=rel)


# ---- fake HTTP ---------------------------------------------------------------
class FakeResponse:
    def __init__(self, status=200, content=b""):
        self.status_code = status
        self.content = content
        self.text = content.decode("utf-8", "replace")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code), response=self)


class FakeSession:
    def __init__(self, routes):
        self.headers = {"User-Agent": "requests-default"}
        self.routes = {url: list(seq) for url, seq in routes.items()}
        self.calls: list[tuple[str, str]] = []

    def get(self, url, timeout=None):
        self.calls.append((url, self.headers["User-Agent"]))
        seq = self.routes[url]
        return seq.pop(0) if len(seq) > 1 else seq[0]


def no_network(*args, **kwargs):
    raise AssertionError("network access attempted in an offline test")


# ---- extraction ----------------------------------------------------------------
def test_names_years_and_three_groups_extracted():
    df, report = parse(FIXTURE)
    assert len(df) == 7
    assert report.group_counts == {"National": 1, "Private": 3, "Public": 3}
    years = dict(zip(df["name"], df["founding_year"]))
    assert years["Cairo University"] == 1908
    assert pd.isna(years["Helwan University"])       # blank year stays null
    assert pd.isna(years["Future University"])       # two distinct years -> ambiguous, null
    assert years["Badr University (2005)"] == 2005          # year visible in list item
    assert str(df["founding_year"].dtype) == "Int64"


def test_heading_hierarchy_unknown_h3_keeps_parent_group():
    df, _ = parse(FIXTURE)
    badr = df[df["name"] == "Badr University (2005)"].iloc[0]
    assert badr["group"] == "Private"
    assert badr["section"] == "Giza"


def test_references_section_is_not_extracted():
    df, _ = parse(FIXTURE)
    assert not df["name"].str.contains("Some reference").any()


def test_ambiguous_year_is_logged_not_guessed():
    _, report = parse(FIXTURE)
    assert any("Future University" == item["name"] for item in report.ambiguous_years)


def test_canonical_raw_ref_resolves_to_file_and_locator():
    df, _ = parse(FIXTURE)
    file, locator = parse_raw_ref(df.iloc[0]["raw_ref"])
    assert file == REL
    assert locator == "table1/row1"
    badr_ref = df[df["name"] == "Badr University (2005)"].iloc[0]["raw_ref"]
    assert parse_raw_ref(badr_ref) == (REL, "list1/item1")


def test_duplicate_occurrences_preserved_with_distinct_refs():
    html = FIXTURE.replace(
        "<h2><span>National universities</span></h2>",
        "<h2><span>National universities</span></h2>"
        "<table><tr><th>Name</th><th>Year</th></tr><tr><td>Cairo University</td><td>1908</td></tr></table>",
    )
    df, report = parse(html)
    cairo = df[df["name"] == "Cairo University"]
    assert len(cairo) == 2
    assert cairo["raw_ref"].nunique() == 2
    assert report.duplicate_names == {"Cairo University": 2}


def test_nested_table_rows_counted_once():
    html = """<div class="mw-parser-output"><h2>Public universities</h2>
    <table><tr><th>University</th></tr>
      <tr><td>Outer Univ
        <table><tr><th>University</th></tr><tr><td>Inner Univ</td></tr></table>
      </td></tr>
    </table></div>"""
    df, _ = parse(html)
    assert list(df["name"]) == ["Outer Univ"]


def test_rowspan_name_attributed_to_origin_row_only():
    html = """<div class="mw-parser-output"><h2>Public universities</h2>
    <table><tr><th>Name</th><th>Year</th></tr>
      <tr><td rowspan="2">Alpha Univ</td><td>1900</td></tr>
      <tr><td>1910</td></tr>
    </table></div>"""
    df, report = parse(html)
    assert list(df["name"]) == ["Alpha Univ"]
    assert df.iloc[0]["founding_year"] == 1900
    assert any(s["reason"].startswith("name_cell_spans_from_row") for s in report.skipped)


def test_colspan_does_not_misalign_following_cells():
    html = """<div class="mw-parser-output"><h2>Public universities</h2>
    <table><tr><th>University</th><th>Established</th><th>Notes</th></tr>
      <tr><td colspan="2">Alpha Univ</td><td>remark</td></tr>
      <tr><td>Beta Univ</td><td>1950</td><td>x</td></tr>
    </table></div>"""
    df, _ = parse(html)
    beta = df[df["name"] == "Beta Univ"].iloc[0]
    assert beta["founding_year"] == 1950
    alpha = df[df["name"] == "Alpha Univ"].iloc[0]
    assert pd.isna(alpha["founding_year"])            # spanned cell is not a year


def test_table_without_name_column_is_skipped_and_logged():
    html = """<div class="mw-parser-output"><h2>Public universities</h2>
    <table><tr><th>Campus</th><th>City</th></tr><tr><td>X</td><td>Y</td></tr></table>
    <table><tr><th>Name</th></tr><tr><td>Real Univ</td></tr></table></div>"""
    df, report = parse(html)
    assert list(df["name"]) == ["Real Univ"]
    assert any(s["reason"] == "no_name_column" for s in report.skipped)


def test_missing_content_container_fails_explicitly():
    with pytest.raises(RuntimeError, match="mw-parser-output"):
        parse("<html><body><p>Maintenance page</p></body></html>")


def test_zero_records_fail_explicitly():
    with pytest.raises(RuntimeError, match="No universities"):
        parse('<div class="mw-parser-output"><h2>References</h2><ul><li>x</li></ul></div>')


def test_offline_parse_makes_no_http_request(monkeypatch):
    monkeypatch.setattr(requests.Session, "get", no_network)
    df, _ = parse(FIXTURE)
    assert len(df) == 7


# ---- cache, integrity, provenance -----------------------------------------------
def _registered_project(tmp_path: Path, body: bytes, retrieved: str) -> tuple[Path, str]:
    raw = tmp_path / "data" / "raw" / "wikipedia"
    raw.mkdir(parents=True)
    path = raw / "list_of_universities_in_egypt__20260101T000000Z.html"
    path.write_bytes(body)
    digest = hashlib.sha256(body).hexdigest()
    manifest = tmp_path / "data" / "raw" / "MANIFEST.csv"
    pd.DataFrame([{"file": path.relative_to(tmp_path).as_posix(), "source_url": S.PAGE_URL,
                   "retrieved_at_utc": retrieved, "sha256": digest, "rows": 7, "notes": "t"}]
                 ).to_csv(manifest, index=False)
    return path, digest


def test_verified_cache_reuse_makes_no_network_and_keeps_original_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(requests.Session, "get", no_network)
    body = FIXTURE.encode("utf-8")
    path, digest = _registered_project(tmp_path, body, "2026-01-01T00:00:00Z")
    os.utime(path, (0, 0))                            # mtime must NOT be used
    snap = S.load_verified_snapshot(path, expected_sha256=digest, project_root=tmp_path,
                                    manifest_path=tmp_path / "data" / "raw" / "MANIFEST.csv")
    assert snap.provenance_status == "verified_registered"
    assert snap.retrieved_at_utc == "2026-01-01T00:00:00Z"


def test_tampered_bytes_are_rejected(tmp_path):
    body = FIXTURE.encode("utf-8")
    path, digest = _registered_project(tmp_path, body, "2026-01-01T00:00:00Z")
    path.write_bytes(body.replace(b"Cairo", b"Caira"))
    with pytest.raises(S.SnapshotIntegrityError, match="SHA256 mismatch"):
        S.load_verified_snapshot(path, expected_sha256=digest, project_root=tmp_path,
                                 manifest_path=tmp_path / "data" / "raw" / "MANIFEST.csv")


def test_unregistered_file_is_not_trusted(tmp_path):
    body = FIXTURE.encode("utf-8")
    path, digest = _registered_project(tmp_path, body, "2026-01-01T00:00:00Z")
    (tmp_path / "data" / "raw" / "MANIFEST.csv").unlink()
    with pytest.raises(S.SnapshotIntegrityError, match="not registered"):
        S.load_verified_snapshot(path, expected_sha256=digest, project_root=tmp_path,
                                 manifest_path=tmp_path / "data" / "raw" / "MANIFEST.csv")


def test_invalid_registered_timestamp_is_unresolved_not_invented(tmp_path):
    body = FIXTURE.encode("utf-8")
    path, digest = _registered_project(tmp_path, body, "loaded_from_cache")
    snap = S.load_verified_snapshot(path, expected_sha256=digest, project_root=tmp_path,
                                    manifest_path=tmp_path / "data" / "raw" / "MANIFEST.csv")
    assert snap.provenance_status == "timestamp_unresolved"
    assert snap.retrieved_at_utc is None
    with pytest.raises(ValueError):
        S.build_manifest_entry(snap, rows=7)          # cannot register without a real time


def test_contact_missing_fails_before_any_http(monkeypatch, tmp_path):
    monkeypatch.delenv(S.CONTACT_ENV_VAR, raising=False)
    session = FakeSession({S.ROBOTS_URL: [FakeResponse(200, b"")], S.PAGE_URL: [FakeResponse(200, b"x")]})
    with pytest.raises(S.ScraperConfigError):
        S.download_snapshot(project_root=tmp_path, session=session)
    assert session.calls == []


@pytest.mark.parametrize("value", ["your_email@example.com", "not-an-email", "  "])
def test_placeholder_or_invalid_contact_rejected(value):
    with pytest.raises(S.ScraperConfigError):
        S.validate_contact_email(value)


def test_robots_and_page_use_contact_user_agent_and_are_paced(monkeypatch, tmp_path):
    monkeypatch.setenv(S.CONTACT_ENV_VAR, CONTACT)
    session = FakeSession({
        S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow:\n")],
        S.PAGE_URL: [FakeResponse(200, FIXTURE.encode("utf-8"))],
    })
    sleeps: list[float] = []
    pacer = S.RequestPacer(clock=lambda: 0.0, sleep=sleeps.append)
    snap = S.download_snapshot(project_root=tmp_path, session=session, pacer=pacer,
                               now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert [url for url, _ in session.calls] == [S.ROBOTS_URL, S.PAGE_URL]
    assert all(CONTACT in ua for _, ua in session.calls)
    assert sleeps and all(s >= 1.0 for s in sleeps)   # gap between robots and page
    assert snap.retrieved_at_utc == "2026-01-01T00:00:00Z"


def test_robots_denial_blocks_page_request(monkeypatch, tmp_path):
    monkeypatch.setenv(S.CONTACT_ENV_VAR, CONTACT)
    session = FakeSession({
        S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow: /wiki/\n")],
        S.PAGE_URL: [FakeResponse(200, b"x")],
    })
    with pytest.raises(PermissionError):
        S.download_snapshot(project_root=tmp_path, session=session,
                            pacer=S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None))
    assert [url for url, _ in session.calls] == [S.ROBOTS_URL]


def test_503_is_retried_but_403_is_not(monkeypatch, tmp_path):
    monkeypatch.setenv(S.CONTACT_ENV_VAR, CONTACT)
    session = FakeSession({
        S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow:\n")],
        S.PAGE_URL: [FakeResponse(503, b""), FakeResponse(200, FIXTURE.encode("utf-8"))],
    })
    snap = S.download_snapshot(project_root=tmp_path, session=session,
                               pacer=S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None),
                               now=datetime(2026, 1, 2, tzinfo=timezone.utc))
    assert [url for url, _ in session.calls].count(S.PAGE_URL) == 2
    assert snap.sha256 == hashlib.sha256(FIXTURE.encode("utf-8")).hexdigest()

    forbidden = FakeSession({
        S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow:\n")],
        S.PAGE_URL: [FakeResponse(403, b"")],
    })
    with pytest.raises(requests.HTTPError):
        S.download_snapshot(project_root=tmp_path, session=forbidden,
                            pacer=S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None),
                            now=datetime(2026, 1, 3, tzinfo=timezone.utc))
    assert [url for url, _ in forbidden.calls].count(S.PAGE_URL) == 1


def test_exact_bytes_including_crlf_are_saved_and_hashed(monkeypatch, tmp_path):
    monkeypatch.setenv(S.CONTACT_ENV_VAR, CONTACT)
    raw_bytes = FIXTURE.replace("\n", "\r\n").encode("utf-8")
    session = FakeSession({
        S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow:\n")],
        S.PAGE_URL: [FakeResponse(200, raw_bytes)],
    })
    snap = S.download_snapshot(project_root=tmp_path, session=session,
                               pacer=S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None),
                               now=datetime(2026, 1, 4, tzinfo=timezone.utc))
    saved = (tmp_path / snap.rel_path).read_bytes()
    assert saved == raw_bytes
    assert snap.sha256 == hashlib.sha256(raw_bytes).hexdigest()


def test_snapshots_are_immutable(monkeypatch, tmp_path):
    monkeypatch.setenv(S.CONTACT_ENV_VAR, CONTACT)
    when = datetime(2026, 1, 5, tzinfo=timezone.utc)

    def session():
        return FakeSession({
            S.ROBOTS_URL: [FakeResponse(200, b"User-agent: *\nDisallow:\n")],
            S.PAGE_URL: [FakeResponse(200, FIXTURE.encode("utf-8"))],
        })

    pacer = S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None)
    S.download_snapshot(project_root=tmp_path, session=session(), pacer=pacer, now=when)
    with pytest.raises(FileExistsError):
        S.download_snapshot(project_root=tmp_path, session=session(),
                            pacer=S.RequestPacer(clock=lambda: 0.0, sleep=lambda s: None), now=when)


def test_manifest_entry_has_exact_columns_and_proposed_file_is_not_raw(tmp_path):
    snap = S.Snapshot(REL, "a" * 64, "2026-01-01T00:00:00Z", "downloaded", b"")
    entry = S.build_manifest_entry(snap, rows=7)
    assert list(entry) == S.MANIFEST_COLUMNS
    target = tmp_path / "proposed.csv"
    S.write_proposed_manifest_entry(entry, target)
    S.write_proposed_manifest_entry(entry, target)     # idempotent: still one row
    assert len(pd.read_csv(target)) == 1


# ---- synthetic output guard -------------------------------------------------------
def _layout(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project"
    (project / "data" / "interim").mkdir(parents=True)
    (project / "data" / "raw").mkdir(parents=True)
    (project / "demo" / "member3").mkdir(parents=True)
    return project, project / "demo" / "member3"


def test_guard_allows_demo_and_refuses_protected_destinations(tmp_path):
    project, demo = _layout(tmp_path)
    protected = project / "data" / "interim" / "wikipedia_universities.csv"
    protected.write_text("original\n", encoding="utf-8")
    manifest = project / "data" / "raw" / "MANIFEST.csv"
    manifest.write_text("file\n", encoding="utf-8")
    df = pd.DataFrame({"a": [1]})

    with pytest.raises(OutputGuardError):
        write_synthetic_csv(df, protected, synthetic=False, project_root=project, demo_root=demo)
    with pytest.raises(OutputGuardError):
        write_synthetic_csv(df, protected, synthetic=True, project_root=project, demo_root=demo)
    with pytest.raises(OutputGuardError):
        write_synthetic_csv(df, manifest, synthetic=True, project_root=project, demo_root=demo)
    with pytest.raises(OutputGuardError):
        write_synthetic_csv(df, demo / ".." / "data" / "interim" / "x.csv", synthetic=True,
                            project_root=project, demo_root=demo)
    with pytest.raises(OutputGuardError):
        write_synthetic_csv(df, project / "reports" / "custom.csv", synthetic=True,
                            project_root=project, demo_root=demo,
                            protected_extra=[project / "reports" / "custom.csv"])
    assert protected.read_text(encoding="utf-8") == "original\n"
    assert manifest.read_text(encoding="utf-8") == "file\n"

    written = write_synthetic_csv(df, demo / "out" / "synthetic.csv", synthetic=True,
                                  project_root=project, demo_root=demo)
    assert written == (demo / "out" / "synthetic.csv").resolve()
    assert written.read_text(encoding="utf-8").startswith("a")


def test_guard_blocks_symlink_escape(tmp_path):
    project, demo = _layout(tmp_path)
    real_interim = project / "data" / "interim"
    link = demo / "escape"
    try:
        link.symlink_to(real_interim, target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation not permitted for this account (Windows needs Developer Mode/admin)")
    with pytest.raises(OutputGuardError):
        write_synthetic_csv(pd.DataFrame({"a": [1]}), link / "wikipedia_universities.csv",
                            synthetic=True, project_root=project, demo_root=demo)
    assert list(real_interim.iterdir()) == []


def test_guard_refuses_demo_root_that_overlaps_protected_data(tmp_path):
    project, _ = _layout(tmp_path)
    with pytest.raises(OutputGuardError, match="overlaps"):
        write_synthetic_csv(pd.DataFrame({"a": [1]}), project / "data" / "interim" / "x.csv",
                            synthetic=True, project_root=project, demo_root=project / "data")
