from __future__ import annotations

from pathlib import Path
import json

import pytest

from scripts.member2 import pilot
from src import api, collect

CAIRO = "https://ror.org/03q21mh05"
AUC = "https://ror.org/0176yqn58"
ALEXANDRIA = "https://ror.org/00mzz1w90"


class _Elapsed:
    def total_seconds(self):
        return 0.01


class _Response:
    def __init__(self, data, status=200):
        self._data = data
        self.status_code = status
        self.headers = {"Content-Type": "application/json"}
        self.url = "https://api.test/safe"
        self.elapsed = _Elapsed()
        self.content = json.dumps(data).encode("utf-8")

    def json(self):
        return self._data


class _Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    def get(self, url, **kwargs):
        self.calls += 1
        return self.responses.pop(0)


def _config(tmp_path: Path) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(
        "paths:\n  raw: data/raw\n  interim: data/interim\n  final: data/final\n"
        "  rejected: data/rejected\n  reports: reports\n  manifest: data/raw/MANIFEST.csv\n"
        "api:\n  timeout_seconds: 30\n  max_retries: 3\n  backoff_seconds: 2\n",
        encoding="utf-8",
    )
    return path


def test_exploration_caps_ror_count_before_network(tmp_path):
    with pytest.raises(ValueError, match="1-2"):
        pilot.run_pilot(
            ror_ids=[CAIRO, AUC, ALEXANDRIA],
            years=[2024],
            limit=10,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_exploration_caps_records_before_network(tmp_path):
    with pytest.raises(ValueError, match="5-10"):
        pilot.run_pilot(
            ror_ids=[CAIRO],
            years=[2024],
            limit=11,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


@pytest.mark.parametrize("year", [2015, 2026])
def test_only_complete_proposed_years_are_allowed(tmp_path, year):
    with pytest.raises(ValueError, match="2016-2025"):
        pilot.run_pilot(
            ror_ids=[CAIRO],
            years=[year],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_tiny_pilot_rejects_multiple_years_before_transport(tmp_path):
    session = _Session()
    with pytest.raises(ValueError, match="exactly one"):
        pilot.run_pilot(
            ror_ids=[CAIRO], years=[2023, 2024], limit=5,
            approved_bounded_pilot=False, work_types=[], config_path=_config(tmp_path),
            output_base=tmp_path / "runs", session=session,
        )
    assert session.calls == 0
    assert not (tmp_path / "runs").exists()


def test_missing_openalex_key_stops_before_files_or_network(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    with pytest.raises(RuntimeError, match="OPENALEX_API_KEY"):
        pilot.run_pilot(
            ror_ids=[CAIRO],
            years=[2024],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_missing_contact_email_stops_before_files_or_network(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "not-a-real-key")
    monkeypatch.delenv("CONTACT_EMAIL", raising=False)
    with pytest.raises(RuntimeError, match="CONTACT_EMAIL"):
        pilot.run_pilot(
            ror_ids=[CAIRO],
            years=[2024],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_protected_pilot_root_fails_before_transport_or_mkdir(tmp_path, monkeypatch):
    config = tmp_path / "config.yaml"
    config.write_text(
        "paths:\n  raw: demo/member2/pilot_runs\n  interim: data/interim\n  final: data/final\n"
        "  rejected: data/rejected\n  reports: reports\n  manifest: demo/member2/pilot_runs/MANIFEST.csv\n"
        "api:\n  timeout_seconds: 30\n  max_retries: 0\n  backoff_seconds: 0\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session()
    root = pilot.DEFAULT_OUTPUT_BASE / "guard-test"
    with pytest.raises(PermissionError, match="overlap|protected"):
        pilot.run_pilot(
            ror_ids=[CAIRO], years=[2024], limit=5,
            approved_bounded_pilot=False, work_types=[], config_path=config,
            output_base=pilot.DEFAULT_OUTPUT_BASE, session=session, run_id="guard-test",
        )
    assert session.calls == 0
    assert not root.exists()


def test_ror_lookup_miss_is_preserved_as_unmatched_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session(_Response({"meta": {"next_cursor": None}, "results": []}))
    root = pilot.run_pilot(
        ror_ids=[CAIRO], years=[2024], limit=5,
        approved_bounded_pilot=False, work_types=[], config_path=_config(tmp_path),
        output_base=tmp_path / "runs", session=session, run_id="miss-test",
        cr_independent_limit=0, cr_lookup_limit=0, max_http_attempts=3,
    )
    mapping = (root / "data" / "interim" / "ror_openalex_mapping.csv").read_text(encoding="utf-8")
    report = json.loads((root / "reports" / "pilot_report.json").read_text(encoding="utf-8"))
    assert "unmatched" in mapping and "no_match" in mapping
    assert report["streams"]["ror_lookup"]["missing"] == 1
    assert report["status"] == "partial"


@pytest.mark.parametrize(
    "ror_id,match",
    [("not-a-ror-id", "canonical"), ("https://ror.org/000000000", "eligible")],
)
def test_invalid_or_ineligible_ror_stops_before_directory_and_transport(tmp_path, monkeypatch, ror_id, match):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session()
    output = tmp_path / "runs"
    with pytest.raises(ValueError, match=match):
        pilot.run_pilot(
            ror_ids=[ror_id], years=[2024], limit=5,
            approved_bounded_pilot=False, work_types=[], config_path=_config(tmp_path),
            output_base=output, session=session,
        )
    assert session.calls == 0
    assert not output.exists()


def test_shared_attempt_budget_counts_retries():
    inner = _Session(_Response({}, 503), _Response({}, 503))
    budget = pilot.BudgetedSession(inner, 1)
    with pytest.raises(pilot.AttemptBudgetExceeded):
        budget.get("https://api.test")
        budget.get("https://api.test")
    assert budget.attempts == 1


def test_retry_attempts_keep_stream_and_outcome_evidence():
    budget = pilot.BudgetedSession(_Session(_Response({}, 503), _Response({})), 3)
    budget.set_stream("openalex_works")
    api.request_json(
        budget, "https://api.test", source="openalex", max_retries=1,
        backoff_seconds=0, sleep=lambda _: None,
    )
    assert budget.attempts == 2
    assert [item["stream"] for item in budget.evidence] == ["openalex_works", "openalex_works"]
    assert [item["outcome"] for item in budget.evidence] == ["retryable_http_status", "success"]


def test_partial_inventory(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session(
        _Response({"meta": {"next_cursor": None}, "results": [{"id": "I1", "display_name": "Cairo"}]}),
        _Response({"meta": {"next_cursor": "c2"}, "results": [{"id": f"W{i}"} for i in range(5)]}),
    )
    output = tmp_path / "runs"
    with pytest.raises(IndexError):
        pilot.run_pilot(
            ror_ids=[CAIRO], years=[2024], limit=6,
            approved_bounded_pilot=False, work_types=[], config_path=_config(tmp_path),
            output_base=output, session=session, run_id="p",
            cr_independent_limit=0, cr_lookup_limit=0,
        )
    root = output / "p"
    report = json.loads((root / "reports" / "pilot_report.json").read_text(encoding="utf-8"))
    selection = json.loads((root / "data" / "raw" / "selection.json").read_text(encoding="utf-8"))
    assert report["status"] == "failed"
    assert report["failure"]["stream"] == "openalex_works"
    assert report["failure"]["stage"] == "collection"
    assert report["http_attempts_used"] == 3
    assert sum(item["attempts"] for item in report["streams"].values()) == 3
    assert report["streams"]["openalex_works"]["attempts"] == 2
    assert report["streams"]["openalex_works"]["failed_attempts"] == 1
    assert report["http_attempts"][-1]["stream"] == "openalex_works"
    assert report["http_attempts"][-1]["outcome"] == "transport_exception"
    assert report["streams"]["openalex_works"]["pulled"] == 5
    assert report["streams"]["openalex_works"]["selected"] == 5
    assert report["streams"]["openalex_works"]["unprocessed"] == 5
    assert any(item["stream"] == "openalex_works" for item in selection["files"])


def test_extract_failure_accounting(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session(
        _Response({"meta": {"next_cursor": None}, "results": [{"id": "I1", "display_name": "Cairo"}]}),
        _Response({"meta": {"next_cursor": None}, "results": [
            {"id": "W1", "cited_by_count": True}, {"id": "W2", "cited_by_count": 1},
        ]}),
    )
    output = tmp_path / "runs"
    with pytest.raises(ValueError, match="integer"):
        pilot.run_pilot(
            ror_ids=[CAIRO], years=[2024], limit=5,
            approved_bounded_pilot=False, work_types=[], config_path=_config(tmp_path),
            output_base=output, session=session, run_id="e",
            cr_independent_limit=0, cr_lookup_limit=0,
        )
    root = output / "e"
    report = json.loads((root / "reports" / "pilot_report.json").read_text(encoding="utf-8"))
    selection = json.loads((root / "data" / "raw" / "selection.json").read_text(encoding="utf-8"))
    manifest = (root / "data" / "raw" / "MANIFEST.csv").read_text(encoding="utf-8-sig")
    assert report["status"] == "failed"
    assert report["failure"]["stream"] == "openalex_works"
    assert report["failure"]["stage"] == "extraction"
    assert report["http_attempts_used"] == 2
    assert sum(item["attempts"] for item in report["streams"].values()) == 2
    stream = report["streams"]["openalex_works"]
    assert (stream["pulled"], stream["selected"], stream["extracted"]) == (2, 2, 0)
    assert (stream["rejected"], stream["unprocessed"], stream["accounting_complete"]) == (0, 2, 1)
    assert any(item["stream"] == "openalex_works" for item in selection["files"])
    assert "data/raw/openalex/oa_works_001_2024/page_0001.json" in manifest

@pytest.mark.parametrize(
    ("meta", "status", "reason"),
    [
        ({"next_cursor": None}, "complete", None),
        ({"next_cursor": "page2"}, "partial", "collection_cap_with_continuation"),
        ({}, "partial", "missing_continuation_indicator"),
    ],
)
def test_bounded_pilot_distinguishes_selection_from_coverage(tmp_path, monkeypatch, meta, status, reason):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session(
        _Response({"meta": {"next_cursor": None}, "results": [{"id": "I1"}]}),
        _Response({"meta": meta, "results": [{"id": f"W{i}"} for i in range(5)]}),
    )
    root = pilot.run_pilot(
        ror_ids=[CAIRO], years=[2024], limit=2, approved_bounded_pilot=True,
        work_types=[], config_path=_config(tmp_path), output_base=tmp_path / "runs",
        session=session, run_id="coverage", cr_independent_limit=0, cr_lookup_limit=0,
    )
    report = json.loads((root / "reports/pilot_report.json").read_text(encoding="utf-8"))
    assert report["status"] == status
    assert report["failure"] is None
    expected = [] if reason is None else [
        {"stream": "openalex_works", "query_id": "oa_works_001_2024", "reason": reason}
    ]
    assert report["coverage_limits"] == expected
    counts = report["streams"]["openalex_works"]
    assert [counts[k] for k in ("pulled", "selected", "nonselected", "extracted", "rejected", "unprocessed")] == [5, 2, 3, 2, 0, 0]
    assert session.calls == report["http_attempts_used"] == 2
    raw = root / "data/raw"
    paths, selections = collect.load_selection_inventory(
        raw / "selection.json", raw / "MANIFEST.csv", project_root=root, source="openalex"
    )
    replayed = collect.extract_snapshot_files(paths, source="openalex", project_root=root, selections=selections)
    assert len(replayed) == 2
    output = tmp_path / "replayed.csv"
    collect.write_extract_csv(replayed, output)
    assert output.read_bytes() == (root / "data/interim/openalex_works.csv").read_bytes()


def test_coverage_retains_earlier_caps_across_queries_and_streams(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "dummy")
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    session = _Session(
        _Response({"meta": {"next_cursor": None}, "results": [{"id": "I1", "display_name": "Cairo"}]}),
        _Response({"meta": {"next_cursor": "oa2"}, "results": [{"id": "W1"}, {"id": "W2"}]}),
        _Response({"message": {"items": [{"DOI": "10.1234/a"}, {"DOI": "10.1234/b"}], "next-cursor": "cr2"}}),
        _Response({"meta": {"next_cursor": None}, "results": [{"id": "I2"}]}),
        _Response({"meta": {"next_cursor": None}, "results": [{"id": f"W{i}"} for i in range(3, 6)]}),
    )
    root = pilot.run_pilot(
        ror_ids=[CAIRO, AUC], years=[2024], limit=5, approved_bounded_pilot=False,
        work_types=[], config_path=_config(tmp_path), output_base=tmp_path / "runs",
        session=session, run_id="multiple", cr_independent_limit=2, cr_lookup_limit=0, max_pages=1,
    )
    report = json.loads((root / "reports/pilot_report.json").read_text(encoding="utf-8"))
    assert report["status"] == "partial"
    assert report["coverage_limits"] == [
        {"stream": "openalex_works", "query_id": "oa_works_001_2024", "reason": "collection_cap_with_continuation"},
        {"stream": "crossref_independent", "query_id": "cr_affiliation_001_2024", "reason": "collection_cap_with_continuation"},
    ]
    assert report["streams"]["openalex_works"]["selected"] == 5
    assert report["streams"]["crossref_independent"]["selected"] == 2
    assert session.calls == report["http_attempts_used"] == 5
