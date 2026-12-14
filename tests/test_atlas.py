"""Integration checks against the supplied Project 23 release, with no collection."""

import json
import re
from http.client import HTTPConnection
from threading import Thread
from urllib.parse import urlencode

import pytest

from dashboard import ROOT, Atlas, AtlasServer
from gui.atlas_data import read_at, scan


@pytest.fixture(scope="module")
def release():
    return Atlas(ROOT)


@pytest.fixture(scope="module")
def request_atlas(release):
    with AtlasServer(0, release) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def request(path, params=None, headers=None, method="GET"):
            if params:
                path += "?" + urlencode(params)
            client = HTTPConnection("127.0.0.1", server.server_port, timeout=15)
            try:
                client.request(method, path, headers=headers or {})
                response = client.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            finally:
                client.close()

        yield request
        server.shutdown()
        thread.join()


def data(request, name, **params):
    status, _, body = request(f"/api/{name}", params)
    assert status == 200, body
    return json.loads(body)


def test_overview_reconciles_to_the_released_snapshot(request_atlas):
    overview = data(request_atlas, "overview")
    assert (overview["works"], overview["links"], overview["university_count"]) == (65_074, 89_382, 72)
    assert (overview["raw_files"], overview["datasets"], len(overview["figures"])) == (787, 11, 7)
    assert overview["years"] == [2025]
    assert sum(row["value"] for row in overview["charts"]["sources"]) == overview["works"]
    assert sum(row["value"] for row in overview["charts"]["citations"]) == overview["works"]


def test_publication_lookup_and_full_details(request_atlas, release):
    key = next(key for key, row in release.works.items() if row["doi"] and key in release.countries)
    work = data(request_atlas, "publication", id=key)
    for query in (key, f"https://doi.org/{work['doi']}", work["title"][:40]):
        page = data(request_atlas, "publications", q=query, size=50)
        assert key in {item["work_id"] for item in page["items"]}
    assert work["abstract"] and work["universities"] and work["countries"] and work["source_refs"]
    assert work["field_sources"]
    no_abstract = next(row["work_id"] for _, row in scan(release.works_path) if not row["abstract"])
    assert data(request_atlas, "publication", id=no_abstract)["abstract"] == ""


def test_seek_index_keeps_multiline_utf8_records_intact(tmp_path):
    sample = tmp_path / "multiline.csv"
    sample.write_bytes('\ufeffid,title\r\nA,"Arabic: سطر\r\nsecond line"\r\nB,Next row\r\n'.encode("utf-8"))
    indexed = list(scan(sample))
    assert len(indexed) == 2
    assert list(read_at(sample, [indexed[1][0], indexed[0][0]])) == [
        {"id": "B", "title": "Next row"}, {"id": "A", "title": "Arabic: سطر\r\nsecond line"}]


def test_combined_filters_and_page_boundaries(request_atlas):
    university = data(request_atlas, "universities")[0]["university_id"]
    params = dict(university=university, source="both", type="article", topic="Medicine", sort="cited", size=5)
    first = data(request_atlas, "publications", **params)
    second = data(request_atlas, "publications", page=2, **params)
    assert first["total"] > 10 and first["total"] == second["total"]
    assert not ({row["work_id"] for row in first["items"]} & {row["work_id"] for row in second["items"]})
    assert first["items"][-1]["citation_count"] >= second["items"][0]["citation_count"]
    for entry in first["items"] + second["items"]:
        work = data(request_atlas, "publication", id=entry["work_id"])
        assert work["source_presence"] == "both" and work["work_type"] == "article"
        assert "Medicine" in work["keyword_topics"]
        assert university in {row["university_id"] for row in work["universities"]}
    last = data(request_atlas, "publications", page=100000, **params)
    assert last["page"] == last["pages"] and last["items"]
    assert data(request_atlas, "publications", q="__no_matching_publication__")["total"] == 0


def test_arabic_search_and_profile(request_atlas, release):
    universities = data(request_atlas, "universities", q="جَامِعَة القاهرة", group="Public")
    row, = universities
    university = data(request_atlas, "university", id=row["university_id"])
    assert university["name_en"] == "Cairo University"
    assert university["ror_id"] == row["university_id"]
    assert university["founding_year"] and university["terms"] and university["countries"] and university["topics"]
    key = next(key for key, row in release.works.items() if re.search(r"[\u0621-\u064a]{5}", row["title"]))
    title = release.works[key]["title"]
    assert key in {row["work_id"] for row in data(request_atlas, "publications", q=title[:100])["items"]}


def test_quality_counts_and_pipeline_inputs(request_atlas):
    quality = data(request_atlas, "quality")
    assert quality["summary"] == {"total": 23, "passed": 23, "critical_failures": 0}
    assert quality["matching"] == {"accepted": 67, "unmatched": 43, "rejected": 1}
    assert all(row["status"] != "needs_review" for row in quality["unresolved"])
    assert any(row["value"] > 0 for row in quality["missing"])
    assert any(reason["label"] == "duplicate_source_id" for row in quality["rejected"] for reason in row["reasons"])
    pipeline = data(request_atlas, "pipeline")
    assert len(pipeline["dictionary"]) == 47 and pipeline["changelog"] and pipeline["reconciliation"]


def test_reproducible_trace_and_compressed_sources(request_atlas, release):
    for seed in (23, 58, 133):
        sample = data(request_atlas, "sample", seed=seed)
        assert sample == data(request_atlas, "sample", seed=seed)
        result = data(request_atlas, "trace", id=sample["id"])
        assert result["publication"]["work_id"] == sample["id"] and result["records"]
        raw = data(request_atlas, "raw", id=sample["id"], record=0)
        assert ".json.gz#" in raw["raw_ref"] and raw["record"]
    merged_id = next(key for key, row in release.works.items() if row["source_presence"] == "both")
    merged = data(request_atlas, "trace", id=merged_id)
    assert {row["source"] for row in merged["records"]} == {"openalex", "crossref"}
    assert any(row["changes"] for row in merged["records"])
    for index, row in enumerate(merged["records"]):
        assert data(request_atlas, "raw", id=merged_id, record=index)["raw_ref"] == row["raw_ref"]


def test_route_allowlist_invalid_input_and_browser_headers(request_atlas):
    status, headers, content = request_atlas("/")
    assert status == 200 and b"Egyptian Research Atlas" in content
    assert "script-src 'self'" in headers["Content-Security-Policy"]
    assert request_atlas("/", headers={"Host": "example.invalid"})[0] == 403
    assert request_atlas("/api/overview", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
    for path in ("/.env", "/config.yaml", "/data/final/works.csv", "/figures/%2e%2e/config.yaml", "/figures/../01.png"):
        assert request_atlas(path)[0] == 404
    assert request_atlas("/api/publications", {"size": 5000})[0] == 400
    assert request_atlas("/api/publications", {"page": "oops"})[0] == 400
    assert request_atlas("/api/trace", {"id": "../.env"})[0] == 400
    assert request_atlas("/api/publication", {"id": "W-0000000000000000"})[0] == 404
    assert request_atlas("/api/sample", method="POST")[0] == 501
    for figure in data(request_atlas, "overview")["figures"]:
        status, headers, body = request_atlas(figure["url"])
        assert status == 200 and headers["Content-Type"] == "image/png" and body.startswith(b"\x89PNG")


def test_academic_evidence_filters_figure_metadata_and_examples(request_atlas):
    ledger = data(request_atlas, "compliance", category="Integration & validation", member="Abu Bakr", size=2)
    assert ledger["available"] and len(ledger["categories"]) == 5 and ledger["pages"] > 1
    assert all("Abu Bakr" in row["Responsible member"] for row in ledger["items"])
    matches = data(request_atlas, "evidence-table", kind="matching", status="accepted", q="Deraya")
    assert matches["total"] == 1 and "Seif Ahmed Ibrahim" in matches["items"][0]["review_decision"]
    assert sum(figure["official"] for figure in data(request_atlas, "figures")) == 6
    assert data(request_atlas, "evidence-table", kind="joins")["total"] == 8
    assert data(request_atlas, "demo", key="doi", input="https://doi.org/10.1234/ABC")["result"] == "10.1234/abc"
    assert data(request_atlas, "excerpt", key="abstract")["function"] == "rebuild_abstract"
    assert "الأسئلة الستة" in data(request_atlas, "team")["guide"]


def test_manifest_hash_has_an_explicit_read_only_allowlist(request_atlas):
    manifest = data(request_atlas, "ingestion", source="crossref", size=1)
    assert manifest["total"] == 130
    entry = manifest["items"][0]
    assert "?" not in entry["source_url"]
    result = data(request_atlas, "hash", file=entry["file"])
    assert result["status"] == "verified" and result["expected"] == result["actual"]
    for invalid in (".env", "data/raw/../../.env", "data/raw/MANIFEST.csv"):
        assert request_atlas("/api/hash", {"file": invalid})[0] == 404
    assert request_atlas("/api/excerpt", {"key": "../.env"})[0] == 400
    assert request_atlas("/api/hash", {"file": entry["file"]}, method="POST")[0] == 501


def test_doi_trace_lookup_and_missing_optional_evidence(request_atlas, tmp_path):
    from gui.evidence import Evidence

    key = "W-c0938466442b6d49"
    work = data(request_atlas, "publication", id=key)
    assert data(request_atlas, "locate", q=f"https://doi.org/{work['doi']}")["id"] == key
    assert data(request_atlas, "locate", q=key.lower())["id"] == key
    empty = Evidence()
    empty.root = tmp_path
    assert not empty.compliance("", "", "", "", 1, 20)["available"]
    assert empty.evidence_text("docs/TEAM_MEMBER_DEFENSE_GUIDE_AR.md") is None


def test_research_comparison_and_network_against_relationship_csv(request_atlas, release):
    from collections import defaultdict
    from csv import DictReader

    groups = defaultdict(set)
    with (release.final / "work_university.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in DictReader(stream):
            groups[row["university_id"]].add(row["work_id"])
    a, b = sorted(groups, key=lambda key: -len(groups[key]))[:2]
    comparison = data(request_atlas, "compare", ids=f"{a},{b}")
    assert [row["metrics"]["works"] for row in comparison["universities"]] == [len(groups[a]), len(groups[b])]
    assert comparison["shared"][0]["count"] == len(groups[a] & groups[b])
    assert data(request_atlas, "research-records", pair=f"{a},{b}")["total"] == len(groups[a] & groups[b])
    network = data(request_atlas, "network", focus=a, limit=20, minimum=2)
    pairs = [(edge["a"], edge["b"]) for edge in network["edges"]]
    assert pairs and len(set(pairs)) == len(pairs)
    for edge in network["edges"]:
        left, right = edge["a"], edge["b"]
        assert left < right and a in (left, right)
        assert edge["count"] == len(groups[left] & groups[right]) >= 2


def test_research_analysis_and_prepared_journeys(request_atlas, release):
    from csv import DictReader

    options = data(request_atlas, "research-options")
    with (release.final / "work_topic.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(DictReader(stream))
    topic_field = next(key for key in rows[0] if key != "work_id")
    topic = rows[0][topic_field]
    expected = len({row["work_id"] for row in rows if row[topic_field] == topic})
    result = data(request_atlas, "analyze", dimension="topic", topic=topic, limit=72)
    assert next(row for row in result if row["key"] == topic)["works"] == expected
    assert request_atlas("/api/analyze", {"dimension": "country", "metric": "percent"})[0] == 400
    country = next(iter(options["dimensions"]["country"]))
    assert request_atlas("/api/analyze", {"country": country, "metric": "percent"})[0] == 400
    other = next(key for key in options["dimensions"]["topic"] if key != topic)
    topic_keys = {row["work_id"] for row in rows if row[topic_field] == topic}
    other_keys = {row["work_id"] for row in rows if row[topic_field] == other}
    records = data(request_atlas, "research-records", topic=topic, group_dimension="topic", group_value=other)
    assert records["total"] == len(topic_keys & other_keys)
    for work in options["examples"].values():
        for step in range(8):
            assert data(request_atlas, "journey", id=work, step=step)["title"]
