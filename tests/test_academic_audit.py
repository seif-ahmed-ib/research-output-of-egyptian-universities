"""Targeted regressions found in the submission audit."""

from types import SimpleNamespace

import pandas as pd
import pytest

from src import api, files, pipeline, scraping
from src.api import CollectionError, HttpClient
from src.dates import parse_date
from src.integration import doi_merge
from src.transformation import statistics_merge


def test_unset_dois_never_join_even_when_represented_as_nulls():
    left = pd.DataFrame({"source_id": ["a", "b", "c"], "doi": [None, "", "10.1234/shared"]})
    right = pd.DataFrame({"source_id": ["d", "e", "f"], "doi": [pd.NA, "", "10.1234/shared"]})
    joined, stats = doi_merge(left, right)
    assert len(joined) == stats["both"] == 1
    assert stats["openalex_only"] == stats["crossref_only"] == 2


def test_timestamp_without_an_offset_cannot_be_converted_to_utc():
    assert parse_date("2025-01-01T00:05:00") == (None, None, "timestamp_without_utc_offset")
    assert parse_date("2025-01-01T00:05:00+02:00") == ("2024-12-31", 2024, "day")


def test_robots_disallow_stops_before_fetching_the_page(monkeypatch):
    monkeypatch.setattr(scraping, "latest_run", lambda *_: (_ for _ in ()).throw(FileNotFoundError()))
    requests = []

    def get(url):
        requests.append(url)
        return SimpleNamespace(text="User-agent: *\nDisallow: /wiki/")

    ctx = SimpleNamespace(root=None, config={"sources": {"wikipedia_url": "https://example.test/wiki/example"}})
    client = SimpleNamespace(get=get, session=SimpleNamespace(headers={"User-Agent": "CourseProject"}))
    with pytest.raises(CollectionError, match="robots.txt does not allow"):
        scraping.collect_wikipedia(ctx, client)
    assert requests == ["https://example.test/robots.txt"]


def test_collection_rejects_a_subsecond_wikipedia_delay(monkeypatch):
    monkeypatch.setattr(pipeline, "load_env", lambda _: None)
    monkeypatch.setenv("CONTACT_EMAIL", "course@example.test")
    ctx = SimpleNamespace(root=None, config={"http": {"min_delay_seconds": 0.5}})
    with pytest.raises(ValueError, match="at least 1"):
        pipeline.run_collection(ctx, SimpleNamespace(only=["wikipedia"], sample=0))


def test_statistics_join_excludes_missing_keys_and_reports_endpoint_counts():
    left = pd.DataFrame({"id": ["match", "", None, "missing-right"]})
    right = pd.DataFrame({"id": ["match", "", None, "missing-left"]})
    audit = []
    result = statistics_merge(left, right, "id", "test join", audit)
    assert result["id"].tolist() == ["match"]
    assert audit[0][-2:] == ("1 links; 1 right rows", "3 links; 3 right rows")


def test_controlled_acquisition_demo_does_not_use_network(tmp_path, monkeypatch):
    clock = [0.0]
    requests = []
    html = b"<h2>Public universities</h2><ul><li>Example University (2001)</li></ul>"

    def get(url, params=None, timeout=None):
        requests.append((url, clock[0], timeout))
        if url.endswith("robots.txt"):
            return SimpleNamespace(status_code=200, text="User-agent: *\nAllow: /wiki/")
        return SimpleNamespace(status_code=200, content=html)

    def sleep(delay):
        clock[0] += delay

    monkeypatch.setattr(api.time, "monotonic", lambda: clock[0])
    session = SimpleNamespace(get=get, headers={})
    client = HttpClient({"max_retries": 2, "max_requests": 4, "min_delay_seconds": 1,
                         "timeout_seconds": 60, "backoff_seconds": 2}, "fixture@example.test", session, sleep)
    url = "https://example.test/wiki/List_of_universities"
    ctx = SimpleNamespace(root=tmp_path, config={"sources": {"wikipedia_url": url}})
    scraping.collect_wikipedia(ctx, client)
    scraping.collect_wikipedia(ctx, client)
    assert [(path, timeout) for path, _, timeout in requests] == [("https://example.test/robots.txt", 60), (url, 60)]
    assert requests[1][1] - requests[0][1] >= 1
    assert "mailto:fixture@example.test" in session.headers["User-Agent"]
    run = files.latest_run(tmp_path, "wikipedia")
    assert (tmp_path / run["files"][0]).read_bytes() == html
    assert files.verify_manifest(tmp_path) == []
