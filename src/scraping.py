
"""Wikipedia university list: fetch, verify, parse (Member 3, Handoff V3 M3-001..008).

Offline parsing takes an explicit file and never performs HTTP or robots
requests. Downloads need an approved contact email in WIKIPEDIA_CONTACT_EMAIL
and fail before any HTTP request when it is missing or invalid.

Raw snapshots are immutable: new downloads get a new dated file name and
are never overwritten. Cached snapshots are trusted only if their bytes match
the hash AND the shared manifest registers that file with that hash.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import logging
import math
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
from bs4 import BeautifulSoup, Tag

from src.output_guard import SyntheticPaths, write_demo_outputs
from src.raw_ref import canonical_raw_ref
from src.scraper_config import PAGE_URL, ScraperConfigError, ScraperSettings, load_settings
from src.scraper_config import ROBOTS_URL as ROBOTS_URL  # explicit re-export (used by tests)

logger = logging.getLogger("scraping")


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "wikipedia"
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"
INTERIM_DIR = PROJECT_ROOT / "data" / "interim"
MANIFEST_PATH = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"          # shared, owned by M1
OUTPUT_CSV = INTERIM_DIR / "wikipedia_universities.csv"
PROPOSED_ENTRY_PATH = PROJECT_ROOT / "docs" / "m3_handoff" / "proposed_manifest_entry_wikipedia.csv"
SNAPSHOT_PREFIX = "list_of_universities_in_egypt"

CONTACT_ENV_VAR = "WIKIPEDIA_CONTACT_EMAIL"
MIN_REQUEST_INTERVAL_SECONDS = 1.0
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

MANIFEST_COLUMNS = ["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]
OUTPUT_COLUMNS = ["name", "founding_year", "group", "section", "source_url", "raw_ref"]

SECTION_GROUPS = {
    "state-funded": "Public",
    "state funded": "Public",
    "public universities": "Public",
    "public": "Public",
    "national universities": "National",
    "national": "National",
    "private universities": "Private",
    "private": "Private",
}
KEYWORD_GROUPS = [
    (re.compile(r"\bprivate\b"), "Private"),
    (re.compile(r"\b(public|state[- ]funded|state[- ]run|governmental)\b"), "Public"),
    (re.compile(r"\bnational\b"), "National"),
]
NAME_HEADERS = {"university", "university name", "name", "institution"}
YEAR_HEADERS = {"year established", "year founded", "founding year", "established", "founded", "year"}
YEAR_PATTERN = re.compile(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PLACEHOLDER_EMAILS = {"your_email@example.com"}


class SnapshotIntegrityError(RuntimeError):
    """Bytes do not match the hash or are not registered; fail closed."""


class RobotsDenied(PermissionError):
    """robots.txt disallows the target page."""


# --------------------------------------------------------------------------
# Configuration and HTTP
# --------------------------------------------------------------------------
def validate_contact_email(value: Optional[str]) -> str:
    """Return the approved contact email or raise before any HTTP request."""
    contact = (value or "").strip()
    if not contact or contact in PLACEHOLDER_EMAILS:
        raise ScraperConfigError(f"set {CONTACT_ENV_VAR} to a real contact address (no HTTP request made)")
    if not EMAIL_PATTERN.fullmatch(contact):
        raise ScraperConfigError(f"{CONTACT_ENV_VAR} is not a valid email (no HTTP request made)")
    return contact


def build_user_agent(contact: str) -> str:
    return ("Project23-EgyptianUniversitiesDataWrangling/1.0 "
            f"(university-list research scraper; contact: {contact})")


class RequestPacer:
    """Enforces a minimum interval between every request, including robots, retries and page."""

    def __init__(self, min_interval: float = MIN_REQUEST_INTERVAL_SECONDS,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self._min = min_interval
        self._clock = clock
        self._sleep = sleep
        self._last: Optional[float] = None

    def wait(self) -> None:
        if self._last is not None:
            elapsed = self._clock() - self._last
            if elapsed < self._min:
                self._sleep(self._min - elapsed)
        self._last = self._clock()

    def pause(self, seconds: float) -> None:
        self._sleep(seconds)


def _retry_after_seconds(value: Optional[str]) -> int | float:
    if not value:
        return 0
    value = value.strip()
    if re.fullmatch(r"[0-9]+", value):
        significant_digits = value.lstrip("0")
        # Delays beyond the sleep API's range must never trigger an early retry.
        return int(significant_digits or "0") if len(significant_digits) <= 18 else float("inf")
    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0, (retry_at - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return 0


def _get_with_retries(session: requests.Session, pacer: RequestPacer, url: str,
                      settings: Optional[ScraperSettings] = None) -> requests.Response:
    """Bounded retries for 429/5xx and connection errors only. Never retries 403 or robots denial."""
    cfg = settings or ScraperSettings()
    max_attempts, timeout, backoff = cfg.max_attempts, cfg.timeout, cfg.backoff
    for attempt in range(1, max_attempts + 1):
        pacer.wait()
        try:
            response = session.get(url, timeout=timeout)
            if response.status_code in RETRYABLE_STATUS and attempt < max_attempts:
                logger.warning("HTTP %s from %s; retry %d/%d", response.status_code, url, attempt, max_attempts)
                server_delay = _retry_after_seconds(response.headers.get("Retry-After"))
                limit = cfg.max_retry_after_seconds
                if not math.isfinite(server_delay):
                    raise requests.HTTPError("Retry-After exceeds the supported delay", response=response)
                if limit is not None and server_delay > limit:
                    raise requests.HTTPError("Retry-After exceeds the configured limit", response=response)
                try:
                    pacer.pause(max(backoff * attempt, server_delay))
                except OverflowError as exc:
                    raise requests.HTTPError("Retry-After exceeds the supported delay", response=response) from exc
                continue
            response.raise_for_status()
            return response
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt == max_attempts:
                raise
            logger.warning("Network error on %s (%s); retry %d/%d", url, type(exc).__name__, attempt, max_attempts)
            pacer.pause(backoff * attempt)
    raise RuntimeError("unreachable")


def check_robots(session: requests.Session, pacer: RequestPacer, user_agent: str,
                 settings: Optional[ScraperSettings] = None) -> None:
    cfg = settings or ScraperSettings()
    response = _get_with_retries(session, pacer, cfg.robots_url, cfg)
    parser = RobotFileParser()
    parser.set_url(cfg.robots_url)
    parser.parse(response.text.splitlines())
    if not parser.can_fetch(user_agent, cfg.page_url):
        raise RobotsDenied("robots.txt does not allow this scraper to fetch the target page; no page download performed")


# --------------------------------------------------------------------------
# Snapshots (raw layer)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Snapshot:
    rel_path: str
    sha256: str
    retrieved_at_utc: Optional[str]
    provenance_status: str
    body: bytes = field(repr=False)
    source_url: str = PAGE_URL


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def iso_utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_valid_utc_timestamp(value: Optional[str]) -> bool:
    if not value or not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset().total_seconds() == 0


def _rel(path: Path, project_root: Path) -> str:
    return Path(path).resolve().relative_to(Path(project_root).resolve()).as_posix()


def download_snapshot(*, project_root: Path = PROJECT_ROOT, raw_dir: Optional[Path] = None,
                      session: Optional[requests.Session] = None, pacer: Optional[RequestPacer] = None,
                      now: Optional[datetime] = None,
                      settings: Optional[ScraperSettings] = None) -> Snapshot:
    """Download the page once as exact bytes into a NEW dated file (never overwrites)."""
    cfg = settings or ScraperSettings()
    contact = validate_contact_email(os.environ.get(CONTACT_ENV_VAR))
    user_agent = build_user_agent(contact)
    owns_session = session is None
    if session is None:
        session = requests.Session()
    try:
        session.headers["User-Agent"] = user_agent
        pacer = pacer or RequestPacer(cfg.min_interval)
        check_robots(session, pacer, user_agent, cfg)
        response = _get_with_retries(session, pacer, cfg.page_url, cfg)
        body = response.content
        retrieved = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)

        target_dir = Path(raw_dir or (Path(project_root) / "data" / "raw" / "wikipedia"))
        path = target_dir / f"{SNAPSHOT_PREFIX}__{retrieved.strftime('%Y%m%dT%H%M%SZ')}.html"
        rel_path = _rel(path, project_root)
        target_dir.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as handle:
            handle.write(body)
        return Snapshot(rel_path, sha256_bytes(body), iso_utc(retrieved), "downloaded", body, cfg.page_url)
    finally:
        if owns_session:
            session.close()


def read_manifest(manifest_path: Path = MANIFEST_PATH) -> pd.DataFrame:
    if not Path(manifest_path).exists():
        return pd.DataFrame(columns=MANIFEST_COLUMNS, dtype=str)
    try:
        with Path(manifest_path).open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, strict=True)
            columns = next(reader, [])
            required = {"file", "source_url", "retrieved_at_utc", "sha256"}
            if not required <= set(columns) or len(set(columns)) != len(columns):
                raise SnapshotIntegrityError("Manifest is missing required columns or has duplicate columns")
            records = []
            for record in reader:
                if not record:
                    continue
                if len(record) != len(columns):
                    raise SnapshotIntegrityError(f"Invalid manifest record at line {reader.line_num}")
                records.append(record)
    except (OSError, csv.Error, UnicodeError) as exc:
        raise SnapshotIntegrityError(f"Cannot read manifest: {manifest_path}") from exc
    return pd.DataFrame(records, columns=columns, dtype=str)


def load_verified_snapshot(path: Path, *, expected_sha256: str, project_root: Path = PROJECT_ROOT,
                           manifest_path: Optional[Path] = None) -> Snapshot:
    """Verify a unique project-relative registration, acquisition time and exact bytes offline."""
    root = Path(project_root).resolve()
    if manifest_path is None:
        manifest_path = root / "data" / "raw" / "MANIFEST.csv"
    path = Path(path).resolve()
    try:
        rel = _rel(path, root)
        canonical_raw_ref(rel, "snapshot")
    except ValueError as exc:
        raise SnapshotIntegrityError("Snapshot must be contained in the project") from exc
    if rel == f"data/raw/wikipedia/{SNAPSHOT_PREFIX}.html" or (
        Path(manifest_path).resolve() == root / "data/raw/wikipedia/MANIFEST.csv"
    ):
        raise SnapshotIntegrityError("Legacy Wikipedia evidence cannot verify a snapshot")
    manifest = read_manifest(manifest_path)
    matches = []
    for file in manifest["file"]:
        try:
            canonical_raw_ref(file, "snapshot")
            candidate = (root / file).resolve()
        except (OSError, RuntimeError, ValueError) as exc:
            raise SnapshotIntegrityError(f"Invalid manifest file: {file!r}") from exc
        matches.append(candidate == path)
    rows = manifest.loc[matches]
    if rows.empty:
        raise SnapshotIntegrityError(f"{rel} is not registered in the shared manifest")
    if len(rows) != 1:
        raise SnapshotIntegrityError(f"{rel} is registered more than once")
    record = rows.iloc[0]
    if record["file"] != rel:
        raise SnapshotIntegrityError(f"Manifest snapshot path is an alias for {rel}")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha256) or (
        record["sha256"].lower() != expected_sha256.lower()
    ):
        raise SnapshotIntegrityError(f"Manifest SHA256 mismatch for {rel}")
    registered = record["retrieved_at_utc"]
    if not is_valid_utc_timestamp(registered):
        raise SnapshotIntegrityError(f"Invalid or unresolved acquisition time for {rel}")
    row_count = record.get("rows", "")
    if row_count and not re.fullmatch(r"[0-9]+", row_count):
        raise SnapshotIntegrityError(f"Invalid manifest rows for {rel}")
    source_url = record["source_url"]
    if not re.fullmatch(r"https?://[^/\s]+(?:/[^\s]*)?", source_url):
        raise SnapshotIntegrityError(f"Invalid manifest source_url for {rel}")
    try:
        body = path.read_bytes()
    except OSError as exc:
        raise SnapshotIntegrityError(f"Cannot read snapshot: {rel}") from exc
    actual = sha256_bytes(body)
    if actual != expected_sha256.lower():
        raise SnapshotIntegrityError(f"SHA256 mismatch for {rel}: expected {expected_sha256}, got {actual}")
    return Snapshot(rel, actual, registered, "verified_registered", body, source_url)


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------
def clean_visible_text(element: Tag) -> str:
    clone = BeautifulSoup(str(element), "html.parser")
    for unwanted in clone.select("sup, style, script, table, .reference, .mw-editsection, .noprint"):
        unwanted.decompose()
    return re.sub(r"\s+", " ", clone.get_text(" ", strip=True)).strip()


def normalize_heading(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold().replace("_", " ")).strip()


def group_from_section(section: Optional[str]) -> str:
    if not section:
        return "Unknown"
    key = normalize_heading(section)
    if key in SECTION_GROUPS:
        return SECTION_GROUPS[key]
    for pattern, group in KEYWORD_GROUPS:
        if pattern.search(key):
            return group
    return "Unknown"


def extract_year(text: str) -> tuple[Optional[int], str]:
    if not text.strip():
        return None, "blank"
    years = sorted({int(m.group(1)) for m in YEAR_PATTERN.finditer(text)})
    if len(years) == 1:
        return years[0], "ok"
    if not years:
        return None, "no_year"
    return None, "ambiguous"


def find_column_index(headers: list[str], candidates: set[str]) -> Optional[int]:
    for index, heading in enumerate(re.sub(r"\s+", " ", h.casefold()).strip() for h in headers):
        if heading in candidates:
            return index
    return None


def _span(cell: Tag, attribute: str) -> int:
    try:
        value = int(str(cell.get(attribute, 1)).strip())
    except ValueError:
        return 1
    return max(1, min(value, 100))


def build_grid(table: Tag) -> list[list[Optional[tuple[Tag, int]]]]:
    own_rows = [tr for tr in table.find_all("tr") if tr.find_parent("table") is table]
    grid: list[list[Optional[tuple[Tag, int]]]] = []
    carry: dict[int, tuple[Tag, int, int]] = {}
    for r, tr in enumerate(own_rows):
        row: dict[int, tuple[Tag, int]] = {}
        for col, (cell, origin, left) in list(carry.items()):
            row[col] = (cell, origin)
            if left - 1 > 0:
                carry[col] = (cell, origin, left - 1)
            else:
                del carry[col]
        col = 0
        for cell in tr.find_all(["th", "td"], recursive=False):
            while col in row:
                col += 1
            colspan, rowspan = _span(cell, "colspan"), _span(cell, "rowspan")
            for offset in range(colspan):
                row[col + offset] = (cell, r)
                if rowspan > 1:
                    carry[col + offset] = (cell, r, rowspan - 1)
            col += colspan
        width = max(row) + 1 if row else 0
        grid.append([row.get(i) for i in range(width)])
    return grid


def _log_skip(skipped: list[dict], locator: str, reason: str) -> None:
    skipped.append({"locator": locator, "reason": reason})


def parse_table(table: Tag, *, section: Optional[str], group: str, locator_base: str,
                rel_path: str, source_url: str, skipped: list[dict], ambiguous: list[dict]) -> list[dict]:
    grid = build_grid(table)
    if not grid:
        return []
    header = [clean_visible_text(entry[0]) if entry else "" for entry in grid[0]]
    name_index = find_column_index(header, NAME_HEADERS)
    year_index = find_column_index(header, YEAR_HEADERS)
    if name_index is None:
        _log_skip(skipped, locator_base, "no_name_column")
        return []

    records = []
    for r, row in enumerate(grid[1:], start=1):
        locator = f"{locator_base}/row{r}"
        entry = row[name_index] if name_index < len(row) else None
        if entry is None:
            _log_skip(skipped, locator, "no_name_cell")
            continue
        cell, origin = entry
        if origin != r:
            _log_skip(skipped, locator, f"name_cell_spans_from_row{origin}")
            continue
        name = clean_visible_text(cell)
        if not name or name.casefold() in NAME_HEADERS:
            _log_skip(skipped, locator, "blank_or_header_name")
            continue
        year = None
        if year_index is not None and year_index < len(row) and row[year_index] is not None:
            year_text = clean_visible_text(row[year_index][0])
            year, status = extract_year(year_text)
            if status == "ambiguous":
                ambiguous.append({"locator": locator, "name": name, "year_text": year_text})
        link = cell.find("a", href=True)
        records.append({
            "name": name,
            "founding_year": year,
            "group": group,
            "section": section or "Unknown",
            "source_url": urljoin(source_url, link["href"]) if link else source_url,
            "raw_ref": canonical_raw_ref(rel_path, locator),
        })
    return records


def parse_list(list_tag: Tag, *, section: Optional[str], group: str, locator_base: str,
               rel_path: str, source_url: str, ambiguous: list[dict]) -> list[dict]:
    records = []
    for item_no, item in enumerate(list_tag.find_all("li", recursive=False), start=1):
        name = clean_visible_text(item)
        if not name:
            continue
        year, status = extract_year(name)
        if status == "ambiguous":
            ambiguous.append({"locator": f"{locator_base}/item{item_no}", "name": name, "year_text": name})
        link = item.find("a", href=True)
        records.append({
            "name": name,
            "founding_year": year,
            "group": group,
            "section": section or "Unknown",
            "source_url": urljoin(source_url, link["href"]) if link else source_url,
            "raw_ref": canonical_raw_ref(rel_path, f"{locator_base}/item{item_no}"),
        })
    return records


@dataclass
class ParseReport:
    rel_path: str
    sha256: str
    rows: int
    group_counts: dict
    missing_years: int
    ambiguous_years: list
    skipped: list
    duplicate_names: dict
    top_level_tables: int
    top_level_lists: int


def parse_snapshot(body: bytes, *, rel_path: str, source_url: str = PAGE_URL) -> tuple[pd.DataFrame, ParseReport]:
    try:
        html = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"snapshot is not valid UTF-8: {exc}") from exc
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one("div.mw-parser-output")
    if content is None:
        raise RuntimeError("Could not find div.mw-parser-output; the page structure may have changed")

    top_tables = [t for t in content.find_all("table") if not _has_ancestor(t, {"table"})]
    table_no = {id(t): i for i, t in enumerate(top_tables, start=1)}
    top_lists = [l for l in content.find_all(["ul", "ol"]) if not _has_ancestor(l, {"table", "ul", "ol"})]
    list_no = {id(l): i for i, l in enumerate(top_lists, start=1)}

    records: list[dict] = []
    skipped: list[dict] = []
    ambiguous: list[dict] = []
    section: Optional[str] = None
    group = "Unknown"
    active_groups: dict[int, str] = {}

    for element in content.find_all(["h2", "h3", "h4", "table", "ul", "ol"]):
        if _has_ancestor(element, {"table", "ul", "ol"}):
            continue
        if element.name in {"h2", "h3", "h4"}:
            section = clean_visible_text(element)
            level = int(element.name[1])
            active_groups = {parent: value for parent, value in active_groups.items() if parent < level}
            found = group_from_section(section)
            if found != "Unknown":
                active_groups[level] = found
            group = next(reversed(active_groups.values()), "Unknown")
            continue
        if element.name == "table":
            records.extend(parse_table(
                element, section=section, group=group, locator_base=f"table{table_no[id(element)]}",
                rel_path=rel_path, source_url=source_url, skipped=skipped, ambiguous=ambiguous))
        elif group != "Unknown":
            records.extend(parse_list(
                element, section=section, group=group, locator_base=f"list{list_no[id(element)]}",
                rel_path=rel_path, source_url=source_url, ambiguous=ambiguous))

    if not records:
        raise RuntimeError("No universities were extracted; check the page structure before accepting empty output")

    df = pd.DataFrame(records, columns=OUTPUT_COLUMNS)
    df["founding_year"] = pd.array(list(df["founding_year"]), dtype="Int64")
    counts = Counter(df["name"])
    report = ParseReport(
        rel_path=rel_path,
        sha256=sha256_bytes(body),
        rows=len(df),
        group_counts={k: int(v) for k, v in df["group"].value_counts().sort_index().items()},
        missing_years=int(df["founding_year"].isna().sum()),
        ambiguous_years=ambiguous,
        skipped=skipped,
        duplicate_names={name: n for name, n in counts.items() if n > 1},
        top_level_tables=len(top_tables),
        top_level_lists=len(top_lists),
    )
    return df, report


def _has_ancestor(tag: Tag, names: set[str]) -> bool:
    return any(parent.name in names for parent in tag.parents)


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
def write_csv_atomic(df: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(path.name + ".staging")
    df.to_csv(staging, index=False, encoding="utf-8", lineterminator="\n")
    os.replace(staging, path)


def build_manifest_entry(
    snapshot: Snapshot,
    rows: int,
    source_url: str = PAGE_URL,
) -> dict:
    if not is_valid_utc_timestamp(snapshot.retrieved_at_utc):
        raise ValueError("cannot register a snapshot without a verified UTC retrieval time")
    return {
        "file": snapshot.rel_path,
        "source_url": source_url,
        "retrieved_at_utc": snapshot.retrieved_at_utc,
        "sha256": snapshot.sha256,
        "rows": rows,
        "notes": f"scraper=Member3; rows=raw extracted occurrences before cleaning; provenance={snapshot.provenance_status}",
    }


def write_proposed_manifest_entry(entry: dict, path: Path = PROPOSED_ENTRY_PATH) -> Path:
    """Proposed row only. Never written into data/raw, never a competing manifest."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([entry], columns=MANIFEST_COLUMNS).to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
    return path


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------
def _configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(name)s: %(message)s")
    logging.Formatter.converter = time.gmtime


def _report_summary(report: ParseReport) -> None:
    logger.info("rows=%d group_counts=%s missing_years=%d", report.rows, report.group_counts, report.missing_years)
    logger.info("duplicate_name_observations=%d ambiguous_years=%d skipped=%d",
                len(report.duplicate_names), len(report.ambiguous_years), len(report.skipped))


def main(argv: Optional[list[str]] = None) -> int:
    _configure_logging()
    parser = argparse.ArgumentParser(description="Wikipedia university list (Member 3)")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch", help="Download once (needs WIKIPEDIA_CONTACT_EMAIL), parse, write proposed manifest entry")
    fetch.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    fetch.add_argument("--out", type=Path, default=OUTPUT_CSV)
    fetch.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="shared config.yaml (optional)")

    parse = sub.add_parser("parse", help="Offline: parse a verified snapshot (no network)")
    parse.add_argument("--snapshot", type=Path, required=True)
    parse.add_argument("--sha256", required=True, help="expected SHA256 of the snapshot bytes")
    parse.add_argument("--manifest", type=Path)
    parse.add_argument("--config", type=Path)
    parse.add_argument("--demo-root", type=Path)
    parse.add_argument("--out", type=Path, default=OUTPUT_CSV)
    parse.add_argument("--synthetic", action="store_true",
                       help="skip manifest verification; output must go under demo/member3")
    args = parser.parse_args(argv)

    try:
        if args.command == "fetch":
            settings = load_settings(args.config)
            snapshot = download_snapshot(raw_dir=args.raw_dir, settings=settings)
            df, report = parse_snapshot(
                snapshot.body,
                rel_path=snapshot.rel_path,
                source_url=settings.page_url,
            )
            if df.empty:
                raise RuntimeError("Wikipedia page was downloaded, but no university rows were parsed; refusing to publish an empty CSV.")
            write_csv_atomic(df, args.out)
            write_proposed_manifest_entry(
                build_manifest_entry(snapshot, len(df), source_url=settings.page_url)
            )
        elif args.synthetic:
            body = args.snapshot.read_bytes()
            if sha256_bytes(body) != args.sha256:
                raise SnapshotIntegrityError("SHA256 mismatch")
            rel = args.snapshot.resolve().relative_to(PROJECT_ROOT).as_posix() if args.snapshot.resolve().is_relative_to(PROJECT_ROOT) else args.snapshot.name
            df, report = parse_snapshot(body, rel_path=rel)
            context = SyntheticPaths.from_config(PROJECT_ROOT, args.config, args.demo_root)
            destinations = context.preflight({"wikipedia": args.out}, read_only=(args.snapshot,))
            write_demo_outputs(destinations, {"wikipedia": df})
        else:
            snapshot = load_verified_snapshot(args.snapshot, expected_sha256=args.sha256,
                                              project_root=PROJECT_ROOT, manifest_path=args.manifest)
            df, report = parse_snapshot(snapshot.body, rel_path=snapshot.rel_path, source_url=snapshot.source_url)
            write_csv_atomic(df, args.out)
            logger.info("provenance=%s retrieved_at_utc=%s", snapshot.provenance_status, snapshot.retrieved_at_utc)
    except (OSError, RuntimeError, ValueError) as exc:
        logger.error("%s", exc)
        return 2
    _report_summary(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
