from __future__ import annotations

from datetime import timedelta
import json
import traceback

import pytest
import requests

from src import api


class FakeElapsed:
    def total_seconds(self):
        return 0.125


class FakeResponse:
    def __init__(self, data=None, *, status=200, headers=None, url="https://example.test/path"):
        self._data = data
        self.status_code = status
        self.headers = headers or {"Content-Type": "application/json"}
        self.url = url
        self.elapsed = FakeElapsed()
        if data is None:
            self.content = b""
        elif isinstance(data, Exception):
            self.content = b"not-json"
        else:
            self.content = json.dumps(data).encode("utf-8")

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if not self.responses:
            raise AssertionError("unexpected request")
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def test_sanitize_url_removes_secrets_and_opaque_cursor():
    safe = api.sanitize_url(
        "https://api.test/works?api_key=secret&mailto=me%40x.test&cursor=abc&rows=10"
    )
    assert "secret" not in safe
    assert "mailto" not in safe
    assert "opaque-cursor" in safe
    assert "rows=10" in safe


def test_request_json_success_keeps_exact_bytes_and_safe_metadata():
    response = FakeResponse(
        {"ok": True},
        headers={"X-RateLimit-Remaining": "9", "Authorization": "secret"},
        url="https://api.test/works?api_key=secret&cursor=*",
    )
    result = api.request_json(FakeSession(response), "https://api.test/works", source="test")
    assert result.data == {"ok": True}
    assert result.content == response.content
    assert result.metadata.attempts == 1
    assert "secret" not in result.metadata.safe_url
    assert result.metadata.headers == {"x-ratelimit-remaining": "9"}


@pytest.mark.parametrize("status", [400, 401, 403])
def test_terminal_client_errors_are_not_retried(status):
    session = FakeSession(FakeResponse({"error": "x"}, status=status), FakeResponse({"ok": True}))
    with pytest.raises(api.ApiRequestError, match=f"HTTP {status}"):
        api.request_json(session, "https://api.test", source="test")
    assert len(session.calls) == 1


def test_retry_429_uses_retry_after():
    session = FakeSession(
        FakeResponse({"error": "rate"}, status=429, headers={"Retry-After": "3"}),
        FakeResponse({"ok": True}),
    )
    waits = []
    result = api.request_json(session, "https://api.test", source="test", sleep=waits.append)
    assert result.metadata.attempts == 2
    assert waits == [3.0]


def test_retry_server_error_uses_exponential_backoff():
    session = FakeSession(
        FakeResponse({"error": "x"}, status=503),
        FakeResponse({"error": "x"}, status=503),
        FakeResponse({"ok": True}),
    )
    waits = []
    api.request_json(session, "https://api.test", source="test", backoff_seconds=2, sleep=waits.append)
    assert waits == [2, 4]


def test_transport_errors_are_bounded():
    session = FakeSession(requests.Timeout(), requests.ConnectionError())
    with pytest.raises(api.ApiRequestError, match="after 2 attempts"):
        api.request_json(
            session,
            "https://api.test",
            source="test",
            max_retries=1,
            sleep=lambda _: None,
        )


def test_transport_exception_chain_cannot_leak_credentials():
    secret_email = "private-contact@example.test"
    secret_key = "dummy-secret-api-key"
    error = requests.ConnectionError(f"failed mailto={secret_email} api_key={secret_key}")
    try:
        api.request_json(
            FakeSession(error),
            f"https://api.test/works?mailto={secret_email}&api_key={secret_key}",
            source="test",
            max_retries=0,
        )
    except api.ApiRequestError as exc:
        rendered = "".join(traceback.format_exception(exc))
    assert secret_email not in rendered
    assert secret_key not in rendered


def test_invalid_json_is_retried_then_succeeds():
    session = FakeSession(FakeResponse(ValueError("bad")), FakeResponse({"ok": True}))
    session.responses[0].content = b"not-json"
    result = api.request_json(
        session,
        "https://api.test",
        source="test",
        sleep=lambda _: None,
    )
    assert result.metadata.attempts == 2


def test_empty_200_body_is_not_a_successful_terminal_page():
    with pytest.raises(api.ApiRequestError, match="invalid JSON"):
        api.request_json(
            FakeSession(FakeResponse(None)),
            "https://api.test",
            source="test",
            max_retries=0,
        )


def test_excessive_retry_after_stops_instead_of_sleeping():
    response = FakeResponse({"error": "rate"}, status=429, headers={"Retry-After": "3600"})
    with pytest.raises(api.ApiRequestError, match="exceeding"):
        api.request_json(FakeSession(response), "https://api.test", source="test")


def test_lookup_404_is_distinct():
    with pytest.raises(api.LookupNotFound):
        api.request_json(
            FakeSession(FakeResponse({"status": "not found"}, status=404)),
            "https://api.test/works/doi",
            source="crossref",
            lookup_404=True,
        )


def _oa_page(items, next_cursor):
    return FakeResponse({"meta": {"next_cursor": next_cursor}, "results": items})


def _cr_page(items, next_cursor="next"):
    return FakeResponse({"message": {"items": items, "next-cursor": next_cursor}})


def test_openalex_cursor_paging_follows_next_cursor():
    session = FakeSession(_oa_page([{"id": "W1"}], "c2"), _oa_page([], None))
    pages = list(api.iter_openalex_pages(session, per_page=1, max_pages=3))
    assert [page.page_number for page in pages] == [1, 2]
    assert pages[-1].terminal
    assert session.calls[1][1]["params"]["cursor"] == "c2"


def test_openalex_sample_cap_marks_truncated_after_full_page():
    session = FakeSession(_oa_page([{"id": "W1"}, {"id": "W2"}], "c2"))
    page = next(api.iter_openalex_pages(session, per_page=2, max_records=1))
    assert page.truncated
    assert len(page.items) == 2  # full pulled page is retained
    assert page.selected_indexes == (0,)


def test_openalex_repeated_cursor_is_rejected():
    with pytest.raises(api.PaginationError, match="did not advance"):
        list(api.iter_openalex_pages(FakeSession(_oa_page([{"id": "W1"}], "*")), per_page=1))


@pytest.mark.parametrize("payload", [{}, {"results": [], "meta": []}, {"results": [1], "meta": {}}])
def test_openalex_malformed_envelope(payload):
    with pytest.raises(api.ApiShapeError):
        list(api.iter_openalex_pages(FakeSession(FakeResponse(payload)), per_page=1))


def test_crossref_cursor_paging_stops_on_short_page():
    session = FakeSession(_cr_page([{"DOI": "10/a"}, {"DOI": "10/b"}], "c2"), _cr_page([], None))
    pages = list(
        api.iter_crossref_pages(
            session,
            contact_email="member@example.org",
            rows=2,
            max_pages=3,
        )
    )
    assert len(pages) == 2
    assert pages[-1].terminal
    assert session.calls[0][1]["params"]["mailto"] == "member@example.org"


def test_crossref_requires_contact_email(monkeypatch):
    monkeypatch.delenv("CONTACT_EMAIL", raising=False)
    with pytest.raises(ValueError, match="CONTACT_EMAIL"):
        list(api.iter_crossref_pages(FakeSession(), rows=1))


def test_crossref_repeated_cursor_is_rejected():
    with pytest.raises(api.PaginationError):
        list(
            api.iter_crossref_pages(
                FakeSession(_cr_page([{"DOI": "10/a"}], "*")),
                contact_email="member@example.org",
                rows=1,
            )
        )


@pytest.mark.parametrize("items", [[], [{"DOI": "10.1234/a"}]])
def test_crossref_terminal_page_allows_repeated_cursor(items):
    page = next(api.iter_crossref_pages(
        FakeSession(_cr_page(items, "*")),
        contact_email="member@example.org",
        rows=2,
    ))
    assert page.terminal


@pytest.mark.parametrize("payload", [{}, {"message": []}, {"message": {"items": [1]}}])
def test_crossref_malformed_envelope(payload):
    with pytest.raises(api.ApiShapeError):
        list(
            api.iter_crossref_pages(
                FakeSession(FakeResponse(payload)),
                contact_email="member@example.org",
                rows=1,
            )
        )


def test_openalex_ror_lookup_is_id_based_and_unique():
    session = FakeSession(_oa_page([{"id": "https://openalex.org/I1", "ror": "https://ror.org/abc"}], None))
    result = api.openalex_institution_by_ror(session, "https://ror.org/abc")
    assert result["id"].endswith("I1")
    assert session.calls[0][1]["params"]["filter"] == "ror:https://ror.org/abc"


def test_crossref_lookup_404_returns_none():
    session = FakeSession(FakeResponse({"status": "not found"}, status=404))
    assert api.crossref_lookup_doi(
        session,
        "10.1234/a/b",
        contact_email="member@example.org",
        request_options={"max_retries": 0},
    ) is None
    assert "%2F" in session.calls[0][0]
