"""Tests grouped by member. All data here is synthetic and no test touches the network."""
import json
import shutil
from pathlib import Path

import pytest
import requests

from src import cleaning, files, pipeline, scraping
from src.abstract_rebuilder import rebuild_abstract
from src.api import CollectionError, HttpClient, public_url
from src.collect import fetch_pages
from src.common import Context, read_rows
from src.dates import check_year, parse_date
from src.demo_data import build_demo, write_demo_config
from src.integration import doi_merge
from src.text_processing import normalize_name, tag_topics, tokenize

CODE_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("a test tried to use the network")
    monkeypatch.setattr(requests.Session, "request", blocked)


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    root = tmp_path_factory.mktemp("demo") / "run"
    build_demo(CODE_ROOT, root)
    pipeline.run(Context(root))
    return root


def table(root, name):
    return read_rows(root / "data" / "final" / f"{name}.csv")


# ---------------------------------------------------------------- Member 1
def test_manifest_detects_a_changed_raw_file(tmp_path):
    files.save_snapshot(tmp_path, "data/raw/x/a.txt", b"original", "synthetic://", 1)
    assert files.verify_manifest(tmp_path) == []
    (tmp_path / "data/raw/x/a.txt").write_bytes(b"edited")
    assert any("mismatch" in p for p in files.verify_manifest(tmp_path))


def test_raw_files_are_never_overwritten(tmp_path):
    files.save_snapshot(tmp_path, "data/raw/x/a.txt", b"one", "synthetic://", 1)
    with pytest.raises(FileExistsError):
        files.save_snapshot(tmp_path, "data/raw/x/a.txt", b"two", "synthetic://", 1)


def test_only_universities_are_selected(demo):
    names = {r["name_en"] for r in read_rows(demo / "data/interim/ror_universities.csv")}
    assert "Cairo University" in names and "Synthetic Research Centre" not in names
    assert "Synthetic Foreign University" not in names


# ---------------------------------------------------------------- Member 2
class FakeResponse:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self.body, self.headers = status, body or {}, headers or {}
        self.content, self.url = json.dumps(self.body).encode(), "https://example.test/works?api_key=SECRET"

    def json(self):
        return self.body


class FakeSession:
    def __init__(self, responses):
        self.responses, self.headers = list(responses), {}

    def get(self, url, params=None, timeout=None):
        return self.responses.pop(0)


SETTINGS = {"max_retries": 3, "max_requests": 10, "min_delay_seconds": 0, "backoff_seconds": 1, "timeout_seconds": 5}


def test_retry_after_429_then_success():
    waits = []
    client = HttpClient(SETTINGS, "a@b.c", FakeSession([FakeResponse(429, headers={"Retry-After": "7"}),
                                                        FakeResponse(200)]), waits.append)
    assert client.get("https://example.test").status_code == 200
    assert 7 in waits


def test_gives_up_after_max_retries_and_hides_secrets():
    client = HttpClient(SETTINGS, "a@b.c", FakeSession([FakeResponse(503)] * 3), lambda s: None)
    with pytest.raises(CollectionError) as error:
        client.get("https://example.test/?api_key=SECRET")
    assert "SECRET" not in str(error.value)
    assert public_url("https://x/y?api_key=K&filter=a&mailto=m@x") == "https://x/y?filter=a"


def test_cursor_paging_saves_every_page(tmp_path):
    pages = [FakeResponse(200, {"results": [1, 2], "meta": {"count": 3, "next_cursor": "b"}}),
             FakeResponse(200, {"results": [3], "meta": {"count": 3, "next_cursor": None}})]
    client = HttpClient(SETTINGS, "a@b.c", FakeSession(pages), lambda s: None)

    class Ctx:
        root = tmp_path

    saved, fetched, total = fetch_pages(Ctx, client, "openalex", "u", {}, "n", lambda b: b["results"],
                                        lambda b: b["meta"]["next_cursor"], lambda b: b["meta"]["count"])
    assert (len(saved), fetched, total) == (2, 3, 3)
    assert files.verify_manifest(tmp_path) == []
    assert all("SECRET" not in row["source_url"] for row in files.read_manifest(tmp_path))


def test_missing_doi_never_matches_missing_doi():
    import pandas as pd
    frame = pd.DataFrame({"doi": ["", "10.1/a"], "source_id": ["1", "2"]})
    _, stats = doi_merge(frame, frame)
    assert (stats["both"], stats["openalex_only"], stats["crossref_only"]) == (1, 1, 1)


# ---------------------------------------------------------------- Member 3
@pytest.mark.parametrize("index, expected", [
    ({"research": [1], "Egyptian": [0]}, ("Egyptian research", "complete")),
    ({"the": [0, 2], "end": [3], "to": [1]}, ("the to the end", "complete")),
    ({"a": [0], "c": [2]}, ("a c", "partial")),
    ({"a": [0], "b": [0]}, ("", "invalid")),
    ({"a": [-1]}, ("", "invalid")),
    (None, ("", "missing")),
    ({}, ("", "missing")),
])
def test_rebuild_abstract(index, expected):
    assert rebuild_abstract(index) == expected


def test_arabic_and_english_normalization():
    assert normalize_name("جامعة الإسكندرية") == normalize_name("جامعه الاسكندريه")
    assert normalize_name("El-Sadat University") == normalize_name("Al Sadat University")


def test_tokens_and_topics():
    assert tokenize("The study of water pollution in 2024") == ["water", "pollution"]
    topics = {"Environment": ["pollution"], "Physics": ["quantum"]}
    assert tag_topics("Water pollution", topics) == ["Environment"]
    assert tag_topics("Pollutionless", topics) == ["Unknown"]


def test_group_comes_from_the_heading_on_a_real_looking_page():
    page = ("<html class='vector-feature-toc-pinned vector-toc-available'><body><div class='mw-parser-output'>"
            "<div class='mw-heading mw-heading2'><h2>Private universities</h2></div>"
            "<table class='wikitable'><tr><th>University</th><th>Year established</th></tr>"
            "<tr><td>Test University<sup>[1]</sup></td><td>2005</td></tr></table></div></body></html>")
    rows = scraping.parse_universities(page.encode(), "data/raw/wikipedia/x.html", "https://en.wikipedia.org/wiki/x")
    assert [(r["name"], r["group"], r["founding_year"]) for r in rows] == [("Test University", "Private", 2005)]


# ---------------------------------------------------------------- Member 4
@pytest.mark.parametrize("value, expected", [
    ("https://doi.org/10.1234/ABC ", "10.1234/abc"), ("doi: 10.5555/x(1)", "10.5555/x(1)"),
    ("11.1234/abc", None), ("", None), (None, None),
])
def test_normalize_doi(value, expected):
    assert cleaning.normalize_doi(value) == expected


def university(ror, name, acronym=""):
    return {"ror_id": ror, "name_en": name, "name_ar": "", "aliases": "[]", "former_names": "[]",
            "acronyms": json.dumps([acronym] if acronym else [])}


MATCHING = {"fuzzy_threshold": 90, "min_margin": 5, "review_floor": 75, "distinguishing_words": ["national"]}


def test_helwan_matches_and_national_branch_does_not():
    universities = [university("r1", "Helwan University", "HU"), university("r2", "Alexandria University")]
    assert cleaning.match_name("Helwan University", "HU", universities, MATCHING)[:2] == ("r1", "exact")
    assert cleaning.match_name("Helwan Universty", "", universities, MATCHING)[4] == "accepted"
    assert cleaning.match_name("Alexandria National University", "", universities, MATCHING)[4] != "accepted"


# Real ROR names, taken from the first full run: these used to be matched wrongly or left for hand review.
REAL = [university("mans", "Mansoura National University", "MNU"), university("benha", "Benha National University", "BNU"),
        university("alex", "Alexandria National University", "ANU"), university("dam", "Damanhour University"),
        university("sadat", "University of Sadat City"), university("arish", "Arish University"),
        university("deraya", "Deraya University"), university("nahda", "Nahda University", "NUB"),
        university("men", "Menoufia University")]
REAL_MATCHING = {**MATCHING, "generic_words": ["university", "national", "of", "the", "in", "for", "and", "egypt"]}


def test_a_different_place_name_is_never_a_fuzzy_match():
    # "Damanhour National University" looks 91% like "Mansoura National University" but is another institution.
    for name in ("Damanhour National University", "Rashid University", "Badya University", "Luxor National University"):
        assert cleaning.match_name(name, "", REAL, REAL_MATCHING)[:5:4] == ("", "unmatched"), name


def test_national_and_public_university_of_the_same_city_are_not_linked():
    assert cleaning.match_name("Damanhour National University", "", REAL, REAL_MATCHING)[4] == "unmatched"
    assert cleaning.match_name("National University of Sadat City", "", REAL, REAL_MATCHING)[4] == "unmatched"
    assert cleaning.match_name("Menoufia National University", "MNU", REAL, REAL_MATCHING, {"MNU"})[4] == "unmatched"


def test_a_typo_in_a_distinguishing_word_still_matches_and_a_shared_abbreviation_does_not():
    assert cleaning.match_name("Benha Naitional University", "BNU", REAL, REAL_MATCHING)[:2] == ("benha", "acronym")
    assert cleaning.match_name("Benha Naitional University", "", REAL, REAL_MATCHING)[::4] == ("benha", "accepted")
    assert cleaning.match_name("Minya National University", "MNU", REAL, REAL_MATCHING, {"MNU"})[0] != "mans"


def test_extra_place_words_go_to_review_not_to_acceptance():
    result = cleaning.match_name("Deraya University in Minya", "", REAL, REAL_MATCHING)
    assert (result[0], result[4]) == ("deraya", "needs_review")


def test_exact_claim_beats_an_earlier_fuzzy_guess_and_duplicates_keep_the_first_row(tmp_path):
    (tmp_path / "data/interim").mkdir(parents=True)
    write_demo_config(CODE_ROOT / "config.yaml", tmp_path / "config.yaml")
    (tmp_path / "manual_matches.csv").write_text("wikipedia_name,ror_id,reviewer,review_note\n", encoding="utf-8")
    columns = ["ror_id", "name_en", "name_ar", "aliases", "former_names", "acronyms", "established", "country_code", "raw_ref"]
    rows = [dict(zip(columns, [u["ror_id"], u["name_en"], "", "[]", "[]", u["acronyms"], "", "EG", "r"])) for u in REAL]
    wiki_columns = ["name", "abbreviation", "founding_year", "group", "section", "source_url", "raw_ref"]
    wiki = [dict(zip(wiki_columns, [n, "", "", g, g, "u", f"w{i}"])) for i, (n, g) in enumerate([
        ("Damanhour National University", "National"), ("Mansoura National University", "National"),
        ("Alexandria National University", "National"), ("The Alexandria National University", "Private")])]
    from src.common import Audit, write_csv
    write_csv(tmp_path / "data/interim/ror_universities.csv", rows, columns)
    write_csv(tmp_path / "data/interim/wikipedia_universities.csv", wiki, wiki_columns)
    audit = Audit()
    cleaning.match_universities(Context(tmp_path), audit)
    matched = {r["name"]: (r["ror_id"], r["status"]) for r in read_rows(tmp_path / "data/interim/university_matching.csv")}
    assert matched["Mansoura National University"] == ("mans", "accepted")
    assert matched["Damanhour National University"][1] == "unmatched"
    assert matched["Alexandria National University"] == ("alex", "accepted")
    assert matched["The Alexandria National University"][1] == "rejected"
    assert [r["reject_reason"] for r in audit.rejects] == ["duplicate_wikipedia_entry"]


def test_duplicates_keep_every_affiliation_and_are_rejected_with_reason(demo):
    rejects = read_rows(demo / "data/rejected/rejected_works.csv")
    assert any(r["reject_reason"].startswith("duplicate_doi; merged into") for r in rejects)
    works = {w["doi"]: w["work_id"] for w in table(demo, "works")}
    pairs = {l["university_id"][-2:] for l in table(demo, "work_university") if l["work_id"] == works["10.1234/two"]}
    assert pairs == {"01", "02"}


# ---------------------------------------------------------------- Member 5
@pytest.mark.parametrize("raw, expected", [
    ("2024-02-29", ("2024-02-29", 2024, "day")), ({"date-parts": [[2023, 6]]}, ("2023-06", 2023, "month")),
    ({"date-parts": [[2023]]}, ("2023", 2023, "year")), ("2023-02-29", (None, None, "impossible_calendar_date")),
    ({"date-parts": [[None]]}, (None, None, "invalid_date_parts")), ("03/04/2024", (None, None, "unrecognised_date_format")),
    ("2025-01-01T00:30:00+02:00", ("2024-12-31", 2024, "day")), (None, (None, None, "missing_date")),
])
def test_parse_date(raw, expected):
    assert parse_date(raw) == expected


def test_year_window():
    scope = {"min_valid_year": 1950, "start_year": 2023, "end_year": 2025}
    assert check_year(2024, scope) is None
    assert check_year(2022, scope) == "year_outside_study_window"
    assert check_year(1949, scope) == "year_outside_1950_to_now"


def test_work_counts_once_per_university_and_egypt_is_not_a_collaborator(demo):
    links = [(l["work_id"], l["university_id"]) for l in table(demo, "work_university")]
    assert len(links) == len(set(links)) == 10
    assert {r["country_code"] for r in table(demo, "work_country")} == {"SA"}
    assert all((demo / "reports/figures" / f"{n:02d}.png").stat().st_size > 5000 for n in range(1, 7))


# ---------------------------------------------------------------- Member 6
def test_demo_counts_reconcile(demo):
    assert len(table(demo, "works")) == 8
    balance = [r["count"] for r in read_rows(demo / "reports/row_count_reconciliation.csv") if r["metric"] == "balance"]
    assert balance and set(balance) == {"0"}


def test_rerun_is_identical(demo, tmp_path):
    before = {p.name: p.read_bytes() for p in (demo / "data/final").glob("*.csv")}
    pipeline.run(Context(demo))
    assert before == {p.name: p.read_bytes() for p in (demo / "data/final").glob("*.csv")}


def test_corrupt_raw_stops_the_run(demo, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(demo, copy)
    with open(copy / "data/raw/wikipedia/synthetic.html", "ab") as handle:
        handle.write(b" ")
    with pytest.raises(SystemExit, match="mismatch"):
        pipeline.run(Context(copy))


def test_failed_validation_keeps_the_previous_release(demo, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(demo, copy)
    before = (copy / "data/final/works.csv").read_bytes()
    path = copy / "data/interim/work_university.csv"
    path.write_text(path.read_text() + "W-missing,https://ror.org/0aaaaaa01\n")
    with pytest.raises(SystemExit, match="work_university_foreign_keys"):
        pipeline.run(Context(copy), only="publish")
    assert (copy / "data/final/works.csv").read_bytes() == before


def test_bad_config_is_refused(tmp_path):
    write_demo_config(CODE_ROOT / "config.yaml", tmp_path / "config.yaml")
    text = (tmp_path / "config.yaml").read_text(encoding="utf-8").replace("start_year: 2023", "start_year: 2030")
    (tmp_path / "config.yaml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        Context(tmp_path)


def test_trace_reaches_the_raw_record(demo):
    from src.provenance import random_keys, trace
    ctx = Context(demo)
    for key in random_keys(ctx, 3, seed=7):
        assert "data/raw/" in trace(ctx, "works", key)
    for name, key in [("universities", "https://ror.org/0aaaaaa02"), ("university_group_stats", "Public")]:
        assert "data/raw/" in trace(ctx, name, key)


class FakeSources:
    """Answers like the four public sources, built from the synthetic files."""

    def __init__(self, demo_root):
        self.headers, self.calls = {}, []
        self.zip = (demo_root / "data/raw/ror/synthetic.zip").read_bytes()
        self.html = (demo_root / "data/raw/wikipedia/synthetic.html").read_bytes()
        self.openalex = files.read_raw_json(demo_root, "data/raw/openalex/synthetic.json.gz")["results"]
        self.crossref = files.read_raw_json(demo_root, "data/raw/crossref/synthetic.json.gz")["message"]["items"]

    def get(self, url, params=None, timeout=None):
        self.calls.append(url)
        params = params or {}
        response = FakeResponse(200)
        response.url = url + "?" + "&".join(f"{k}={v}" for k, v in params.items())
        if "zenodo.org/api" in url:
            response.body = {"files": [{"key": "v9-ror-data.zip", "links": {"self": "https://zenodo.test/file"}}]}
        elif url == "https://zenodo.test/file":
            response.content = self.zip
            return response
        elif url.endswith("robots.txt"):
            response.text = "User-agent: *\nDisallow: /w/"
        elif "wikipedia.org/wiki" in url:
            response.content = self.html
            return response
        elif "openalex" in url:
            year = params["filter"].split("publication_year:")[1][:4]
            found = [w for w in self.openalex if w["publication_date"].startswith(year)]
            response.body = {"meta": {"count": len(found), "next_cursor": None}, "results": found}
        else:  # Crossref repeats the same cursor string on every page
            items = self.crossref if "ror-id:" in params["filter"] and "2024-01-01" in params["filter"] else []
            if "doi:" in params["filter"]:
                items = [i for i in self.crossref if f"doi:{i['DOI'].lower()}" in params["filter"]]
            start = 0 if params.get("cursor", "*") == "*" else 2
            page = items[start:start + 2] if "cursor" in params else items
            response.body = {"message": {"items": page, "total-results": len(items), "next-cursor": "same"}}
        response.content = json.dumps(response.body).encode()
        return response


def test_online_collection_then_offline_run(demo, tmp_path, monkeypatch):
    root = tmp_path / "project"
    (root / "docs").mkdir(parents=True)
    shutil.copyfile(CODE_ROOT / "manual_matches.csv", root / "manual_matches.csv")
    write_demo_config(CODE_ROOT / "config.yaml", root / "config.yaml")
    fake = FakeSources(demo)
    monkeypatch.setenv("CONTACT_EMAIL", "student@example.test")
    monkeypatch.setenv("OPENALEX_API_KEY", "SECRETKEY")
    monkeypatch.setattr(pipeline, "HttpClient",
                        lambda settings, email: HttpClient(settings, email, fake, lambda s: None))
    assert pipeline.main(["collect", "--root", str(root)]) == 0
    assert files.verify_manifest(root) == []
    assert {files.latest_run(root, s)["status"] for s in ("ror", "wikipedia", "openalex", "crossref")} == {"complete"}
    assert "SECRETKEY" not in (root / "data/raw/MANIFEST.csv").read_text(encoding="utf-8")
    calls = len(fake.calls)
    assert pipeline.main(["collect", "--root", str(root)]) == 0  # snapshots are reused, nothing new
    assert len(fake.calls) == calls
    assert pipeline.main(["--root", str(root)]) == 0
    assert len(table(root, "works")) >= 7
    assert pipeline.main(["collect", "--root", str(root), "--sample", "10"]) == 0
    assert (root / "sample_run/data/raw/MANIFEST.csv").exists()
