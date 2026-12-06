"""Reusable HTTP and cursor-paging clients for OpenAlex and Crossref.

The module is deliberately side-effect free: importing it never reads secrets,
makes a request, sleeps, or writes a file.  Callers inject a ``requests.Session``
and may replace ``sleep`` in tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
import time
from typing import Any, Callable, Iterator, Mapping
from urllib.parse import quote, urlencode, urlsplit, urlunsplit, parse_qsl

import requests

from src.logging_utils import get_logger


OPENALEX_BASE_URL = "https://api.openalex.org"
CROSSREF_BASE_URL = "https://api.crossref.org/v1"
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})
SECRET_QUERY_KEYS = frozenset({"api_key", "mailto", "access_token", "token"})
SAFE_RESPONSE_HEADERS = (
    "content-type",
    "retry-after",
    "x-rate-limit-limit",
    "x-rate-limit-remaining",
    "x-rate-limit-reset",
    "x-rate-limit-credits-used",
    "x-ratelimit-limit",
    "x-ratelimit-remaining",
    "x-ratelimit-reset",
    "x-ratelimit-credits-used",
    "x-concurrency-limit",
    "x-api-pool",
)

LOGGER = get_logger("api")


class ApiError(RuntimeError):
    """Base error for an unsuccessful or malformed API response."""


class ApiRequestError(ApiError):
    """Raised after a transport or HTTP request cannot be completed."""


class ApiShapeError(ApiError):
    """Raised when a successful JSON response has an unexpected shape."""


class PaginationError(ApiError):
    """Raised when cursor paging makes no progress or exceeds a safety limit."""


class LookupNotFound(ApiError):
    """A DOI singleton lookup returned HTTP 404."""


@dataclass(frozen=True)
class ResponseMetadata:
    """Non-secret evidence retained for one HTTP response."""

    source: str
    status_code: int
    attempts: int
    retrieved_at_utc: str
    safe_url: str
    headers: dict[str, str]
    elapsed_seconds: float | None


@dataclass(frozen=True)
class JsonResponse:
    """Parsed JSON plus the exact response bytes received by requests."""

    data: Any
    content: bytes
    metadata: ResponseMetadata


@dataclass(frozen=True)
class ApiPage:
    """One validated list page and its paging context."""

    source: str
    query_id: str
    page_number: int
    cursor: str
    next_cursor: str | None
    items: list[dict[str, Any]]
    response: JsonResponse
    terminal: bool
    truncated: bool
    # The immutable snapshot always contains every item returned by the API.
    # This mask records which page positions belong to the bounded sample.
    selected_indexes: tuple[int, ...] | None = None


def sanitize_url(url: str) -> str:
    """Return a URL safe for logs/manifests by removing secret query values."""

    parsed = urlsplit(str(url))
    safe_pairs: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in SECRET_QUERY_KEYS:
            continue
        if lowered == "cursor" and value not in {"", "*"}:
            safe_pairs.append((key, "[opaque-cursor]"))
        else:
            safe_pairs.append((key, value))
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(safe_pairs), ""))


def _safe_response_headers(headers: Mapping[str, Any]) -> dict[str, str]:
    lowered = {str(key).lower(): str(value) for key, value in headers.items()}
    return {key: lowered[key] for key in SAFE_RESPONSE_HEADERS if key in lowered}


def _retry_after_seconds(value: str | None, now: datetime | None = None) -> float | None:
    if value is None or not str(value).strip():
        return None
    text = str(value).strip()
    try:
        seconds = float(text)
        return max(0.0, seconds)
    except ValueError:
        try:
            moment = parsedate_to_datetime(text)
        except (TypeError, ValueError, OverflowError):
            return None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        return max(0.0, (moment.astimezone(timezone.utc) - current).total_seconds())


def _backoff_delay(
    attempt: int,
    backoff_seconds: float,
    retry_after: str | None,
    max_wait_seconds: float,
) -> float:
    explicit = _retry_after_seconds(retry_after)
    delay = explicit if explicit is not None else backoff_seconds * (2 ** (attempt - 1))
    if delay > max_wait_seconds:
        raise ApiRequestError(
            f"Server requested a {delay:.1f}s wait, exceeding the configured "
            f"maximum of {max_wait_seconds:.1f}s"
        )
    return max(0.0, delay)


def _mark_attempt_outcome(session: Any, outcome: str, status: int | None) -> None:
    marker = getattr(session, "mark_last_attempt", None)
    if callable(marker):
        marker(outcome=outcome, status=status)


def request_json(
    session: requests.Session,
    url: str,
    *,
    source: str,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    timeout_seconds: float = 30,
    max_retries: int = 3,
    backoff_seconds: float = 2,
    max_wait_seconds: float = 60,
    sleep: Callable[[float], None] = time.sleep,
    lookup_404: bool = False,
) -> JsonResponse:
    """GET JSON with bounded retries and return parsed data plus exact bytes.

    ``max_retries`` means retries *after* the first request.  Retrying is
    limited to rate limits, transient server errors, transport errors, and a
    malformed JSON body.  Authentication and other client errors are terminal.
    """

    if not isinstance(session, requests.Session) and not hasattr(session, "get"):
        raise TypeError("session must provide a requests-compatible get method")
    if max_retries < 0:
        raise ValueError("max_retries cannot be negative")
    if timeout_seconds <= 0 or backoff_seconds < 0 or max_wait_seconds < 0:
        raise ValueError("timeout and retry delays must be nonnegative, with positive timeout")

    attempts_allowed = max_retries + 1
    safe_request_url = sanitize_url(url)
    last_error: Exception | None = None

    for attempt in range(1, attempts_allowed + 1):
        started = time.monotonic()
        try:
            response = session.get(
                url,
                params=dict(params or {}),
                headers=dict(headers or {}),
                timeout=timeout_seconds,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            # Never retain or chain a transport exception: third-party clients
            # may include the complete URL, headers, or contact data in it.
            last_error = ApiRequestError(f"{source} transport failure: {type(exc).__name__}")
            if attempt >= attempts_allowed:
                raise ApiRequestError(
                    f"{source} request failed after {attempt} attempts: {type(exc).__name__}"
                ) from None
            delay = _backoff_delay(attempt, backoff_seconds, None, max_wait_seconds)
            LOGGER.warning("%s transport retry attempt=%s delay=%.1fs", source, attempt, delay)
            sleep(delay)
            continue

        elapsed = getattr(getattr(response, "elapsed", None), "total_seconds", lambda: None)()
        if elapsed is None:
            elapsed = max(0.0, time.monotonic() - started)
        status = int(response.status_code)
        safe_actual_url = sanitize_url(getattr(response, "url", safe_request_url))
        metadata = ResponseMetadata(
            source=source,
            status_code=status,
            attempts=attempt,
            retrieved_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            safe_url=safe_actual_url,
            headers=_safe_response_headers(response.headers),
            elapsed_seconds=elapsed,
        )

        if status == 404 and lookup_404:
            _mark_attempt_outcome(session, "lookup_not_found", status)
            raise LookupNotFound(f"{source} lookup returned 404")

        if status in RETRYABLE_STATUS:
            _mark_attempt_outcome(session, "retryable_http_status", status)
            if attempt >= attempts_allowed:
                raise ApiRequestError(
                    f"{source} returned HTTP {status} after {attempt} attempts"
                )
            delay = _backoff_delay(
                attempt,
                backoff_seconds,
                response.headers.get("Retry-After"),
                max_wait_seconds,
            )
            LOGGER.warning(
                "%s HTTP retry status=%s attempt=%s delay=%.1fs",
                source,
                status,
                attempt,
                delay,
            )
            sleep(delay)
            continue

        if status < 200 or status >= 300:
            _mark_attempt_outcome(session, "terminal_http_status", status)
            raise ApiRequestError(f"{source} returned terminal HTTP {status}")

        content = bytes(response.content)
        if not content:
            last_error = ApiShapeError(f"{source} returned an empty HTTP 200 body")
        else:
            try:
                data = response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                last_error = ApiShapeError(f"{source} returned invalid JSON")
            else:
                _mark_attempt_outcome(session, "success", status)
                return JsonResponse(data=data, content=content, metadata=metadata)

        _mark_attempt_outcome(session, "invalid_json", status)

        if attempt >= attempts_allowed:
            raise ApiRequestError(
                f"{source} returned invalid JSON after {attempt} attempts"
            ) from None
        delay = _backoff_delay(attempt, backoff_seconds, None, max_wait_seconds)
        LOGGER.warning("%s JSON retry attempt=%s delay=%.1fs", source, attempt, delay)
        sleep(delay)

    raise ApiRequestError(f"{source} request failed") from None


def _authorization_header(api_key: str | None) -> dict[str, str]:
    key = api_key if api_key is not None else os.environ.get("OPENALEX_API_KEY")
    return {"Authorization": f"Bearer {key.strip()}"} if isinstance(key, str) and key.strip() else {}


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ApiShapeError(f"{label} must be a JSON object")
    return value


def iter_openalex_pages(
    session: requests.Session,
    *,
    endpoint: str = "works",
    params: Mapping[str, Any] | None = None,
    query_id: str = "query_001",
    api_key: str | None = None,
    per_page: int = 100,
    max_pages: int = 10,
    max_records: int | None = None,
    request_options: Mapping[str, Any] | None = None,
) -> Iterator[ApiPage]:
    """Yield validated OpenAlex cursor pages with hard safety caps."""

    if not 1 <= per_page <= 100:
        raise ValueError("OpenAlex per_page must be between 1 and 100")
    if max_pages <= 0 or (max_records is not None and max_records <= 0):
        raise ValueError("paging caps must be positive")
    cursor = "*"
    seen_cursors: set[str] = set()
    pulled = 0
    base_params = dict(params or {})

    for page_number in range(1, max_pages + 1):
        if cursor in seen_cursors:
            raise PaginationError("OpenAlex cursor repeated before request")
        seen_cursors.add(cursor)
        page_params = {**base_params, "per_page": per_page, "cursor": cursor}
        response = request_json(
            session,
            f"{OPENALEX_BASE_URL}/{endpoint.lstrip('/')}",
            source="openalex",
            params=page_params,
            headers=_authorization_header(api_key),
            **dict(request_options or {}),
        )
        payload = _require_mapping(response.data, "OpenAlex response")
        results = payload.get("results")
        meta = payload.get("meta")
        if not isinstance(results, list) or not isinstance(meta, dict):
            raise ApiShapeError("OpenAlex list response requires results[] and meta{}")
        if not all(isinstance(item, dict) for item in results):
            raise ApiShapeError("OpenAlex results must contain JSON objects")
        next_cursor = meta.get("next_cursor")
        if next_cursor is not None and not isinstance(next_cursor, str):
            raise ApiShapeError("OpenAlex meta.next_cursor must be a string or null")
        terminal = not results and next_cursor is None
        if not terminal and (next_cursor == cursor or (next_cursor is not None and next_cursor in seen_cursors)):
            raise PaginationError("OpenAlex cursor did not advance")

        remaining = len(results) if max_records is None else max(0, max_records - pulled)
        selected_indexes = tuple(range(min(len(results), remaining)))
        pulled += len(selected_indexes)
        capped = (max_records is not None and pulled >= max_records) or page_number >= max_pages
        truncated = capped and not terminal and next_cursor is not None
        yield ApiPage(
            source="openalex",
            query_id=query_id,
            page_number=page_number,
            cursor=cursor,
            next_cursor=next_cursor,
            items=results,
            response=response,
            terminal=terminal,
            truncated=truncated,
            selected_indexes=selected_indexes,
        )
        if terminal or capped or next_cursor is None:
            return
        cursor = next_cursor


def iter_crossref_pages(
    session: requests.Session,
    *,
    params: Mapping[str, Any] | None = None,
    query_id: str = "query_001",
    contact_email: str | None = None,
    rows: int = 100,
    max_pages: int = 10,
    max_records: int | None = None,
    request_options: Mapping[str, Any] | None = None,
) -> Iterator[ApiPage]:
    """Yield validated Crossref cursor pages with hard safety caps."""

    if not 1 <= rows <= 1000:
        raise ValueError("Crossref rows must be between 1 and 1000")
    if max_pages <= 0 or (max_records is not None and max_records <= 0):
        raise ValueError("paging caps must be positive")
    email = contact_email if contact_email is not None else os.environ.get("CONTACT_EMAIL")
    if not isinstance(email, str) or "@" not in email or not email.strip():
        raise ValueError("Crossref polite access requires CONTACT_EMAIL")

    cursor = "*"
    seen_cursors: set[str] = set()
    pulled = 0
    base_params = dict(params or {})

    for page_number in range(1, max_pages + 1):
        if cursor in seen_cursors:
            raise PaginationError("Crossref cursor repeated before request")
        seen_cursors.add(cursor)
        page_params = {
            **base_params,
            "rows": rows,
            "cursor": cursor,
            "mailto": email.strip(),
        }
        response = request_json(
            session,
            f"{CROSSREF_BASE_URL}/works",
            source="crossref",
            params=page_params,
            headers={"User-Agent": f"project23-member2/1.0 (mailto:{email.strip()})"},
            **dict(request_options or {}),
        )
        payload = _require_mapping(response.data, "Crossref response")
        message = payload.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("items"), list):
            raise ApiShapeError("Crossref list response requires message.items[]")
        items = message["items"]
        if not all(isinstance(item, dict) for item in items):
            raise ApiShapeError("Crossref items must contain JSON objects")
        next_cursor = message.get("next-cursor")
        if next_cursor is not None and not isinstance(next_cursor, str):
            raise ApiShapeError("Crossref message.next-cursor must be a string or null")
        terminal = len(items) < rows or next_cursor is None
        if not terminal and (next_cursor == cursor or (next_cursor is not None and next_cursor in seen_cursors)):
            raise PaginationError("Crossref cursor did not advance")

        remaining = len(items) if max_records is None else max(0, max_records - pulled)
        selected_indexes = tuple(range(min(len(items), remaining)))
        pulled += len(selected_indexes)
        capped = (max_records is not None and pulled >= max_records) or page_number >= max_pages
        truncated = capped and not terminal
        yield ApiPage(
            source="crossref",
            query_id=query_id,
            page_number=page_number,
            cursor=cursor,
            next_cursor=next_cursor,
            items=items,
            response=response,
            terminal=terminal,
            truncated=truncated,
            selected_indexes=selected_indexes,
        )
        if terminal or capped:
            return
        cursor = next_cursor


def openalex_institution_by_ror(
    session: requests.Session,
    ror_id: str,
    *,
    api_key: str | None = None,
    request_options: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Resolve exactly one OpenAlex institution for a ROR ID."""

    pages = iter_openalex_pages(
        session,
        endpoint="institutions",
        params={"filter": f"ror:{ror_id}"},
        api_key=api_key,
        per_page=2,
        max_pages=1,
        max_records=2,
        request_options=request_options,
    )
    items = next(pages).items
    if not items:
        return None
    if len(items) != 1:
        raise ApiShapeError(f"ROR lookup returned {len(items)} OpenAlex institutions")
    return items[0]


def crossref_lookup_doi(
    session: requests.Session,
    doi: str,
    *,
    contact_email: str | None = None,
    request_options: Mapping[str, Any] | None = None,
) -> JsonResponse | None:
    """Return one Crossref DOI record, or ``None`` for a documented 404."""

    email = contact_email if contact_email is not None else os.environ.get("CONTACT_EMAIL")
    if not isinstance(email, str) or "@" not in email or not email.strip():
        raise ValueError("Crossref polite access requires CONTACT_EMAIL")
    try:
        response = request_json(
            session,
            f"{CROSSREF_BASE_URL}/works/{quote(doi, safe='')}",
            source="crossref",
            params={"mailto": email.strip()},
            headers={"User-Agent": f"project23-member2/1.0 (mailto:{email.strip()})"},
            lookup_404=True,
            **dict(request_options or {}),
        )
    except LookupNotFound:
        return None
    payload = _require_mapping(response.data, "Crossref lookup response")
    if not isinstance(payload.get("message"), dict):
        raise ApiShapeError("Crossref lookup response requires message{}")
    return response
