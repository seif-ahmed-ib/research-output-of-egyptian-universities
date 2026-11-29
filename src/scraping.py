
from __future__ import annotations

import hashlib
import logging
import os
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger("scraping")

PAGE_URL = "https://en.wikipedia.org/wiki/List_of_universities_in_Egypt"
ROBOTS_URL = "https://en.wikipedia.org/robots.txt"

# Project root = the folder that contains src/ (this file is src/scraping.py)
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "wikipedia"   # cached HTML
INTERIM_DIR = PROJECT_ROOT / "data" / "interim"          # output CSVs
REJECTED_DIR = INTERIM_DIR

HTML_CACHE = RAW_DIR / "list_of_universities_in_egypt.html"
MANIFEST_PATH = PROJECT_ROOT / "data" / "raw" / "MANIFEST.csv"
OUTPUT_CSV = INTERIM_DIR / "wikipedia_universities.csv"
REJECTED_CSV = REJECTED_DIR / "rejected_universities_wikipedia.csv"

# Path of the cached HTML as written in MANIFEST and in raw_ref.
RAW_REF_BASE = HTML_CACHE.relative_to(PROJECT_ROOT).as_posix()

# Set WIKIPEDIA_CONTACT_EMAIL in your environment (later: read from config.yaml).
CONTACT_EMAIL = os.getenv("WIKIPEDIA_CONTACT_EMAIL", "your_email@example.com")

USER_AGENT = (
    "Project23-EgyptianUniversitiesDataWrangling/1.0 "
    f"(university-list research scraper; contact: {CONTACT_EMAIL})"
)

REQUEST_TIMEOUT = 30
MIN_REQUEST_INTERVAL_SECONDS = 1.0

MANIFEST_COLUMNS = [
    "file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes",
]
OUTPUT_COLUMNS = ["name", "founding_year", "group", "section", "source_url", "raw_ref"]

# Exact section headings -> project group labels.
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

# Fallback keyword rules (checked in this order) for headings such as
# "Private universities in Cairo" or "Egyptian national universities".
KEYWORD_GROUPS = [
    (re.compile(r"\bprivate\b"), "Private"),
    (re.compile(r"\b(public|state[- ]funded|state[- ]run|governmental)\b"), "Public"),
    (re.compile(r"\bnational\b"), "National"),
]

NAME_HEADERS = {"university", "university name", "name", "institution"}
YEAR_HEADERS = {
    "year established",
    "year founded",
    "founding year",
    "established",
    "founded",
    "year",
}

# Arabic diacritics (tashkeel), tatweel, and superscript alef.
ARABIC_TASHKEEL_AND_TATWEEL = re.compile(r"[\u0640\u064B-\u0652\u0670]")
# Alef with hamza above/below, alef with madda, alef wasla -> bare alef.
ARABIC_ALEF_VARIANTS = re.compile(r"[\u0622\u0623\u0625\u0671]")


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(content: str) -> str:
    """SHA256 of the exact UTF-8 bytes saved in the cache."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def clean_visible_text(element: Tag) -> str:
    """Visible text without footnote superscripts; original wording preserved."""
    clone = BeautifulSoup(str(element), "html.parser")
    for unwanted in clone.select(
        "sup, style, script, .reference, .mw-editsection, .noprint"
    ):
        unwanted.decompose()
    text = clone.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def normalize_heading(value: str) -> str:
    value = value.casefold().replace("_", " ")
    return re.sub(r"\s+", " ", value).strip()


def normalize_name(value: str) -> str:
    """
    Matching key only. The original name is never replaced in the output.

    Unicode NFKC; removes Arabic tashkeel and tatweel; unifies alef variants
    to bare alef and alef maksura to yaa; turns punctuation into spaces;
    collapses spaces; casefold. Taa marbuta is deliberately NOT changed.
    """
    text = unicodedata.normalize("NFKC", value)
    text = ARABIC_TASHKEEL_AND_TATWEEL.sub("", text)
    text = ARABIC_ALEF_VARIANTS.sub("\u0627", text)
    text = text.replace("\u0649", "\u064A")  # alef maksura -> yaa
    text = re.sub(r"[^\w\s]", " ", text)     # punctuation -> space
    text = re.sub(r"\s+", " ", text).strip()
    return text.casefold()


def group_from_section(section: Optional[str]) -> str:
    """Map a section heading to Public / National / Private / Unknown."""
    if not section:
        return "Unknown"
    key = normalize_heading(section)
    if key in SECTION_GROUPS:
        return SECTION_GROUPS[key]
    for pattern, group in KEYWORD_GROUPS:
        if pattern.search(key):
            return group
    return "Unknown"


def extract_year(text: str) -> Optional[int]:
    """First plausible 4-digit year (1500-2099); None if absent (never guessed)."""
    match = re.search(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)", text)
    return int(match.group(1)) if match else None


def has_ancestor(tag: Tag, names: set[str]) -> bool:
    """True if any ancestor of tag has one of the given tag names."""
    return any(parent.name in names for parent in tag.parents)


# --------------------------------------------------------------------------
# Download / cache
# --------------------------------------------------------------------------
def check_robots_permission(session: requests.Session) -> None:
    user_agent = session.headers.get("User-Agent", USER_AGENT)
    response = session.get(ROBOTS_URL, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()

    parser = RobotFileParser()
    parser.set_url(ROBOTS_URL)
    parser.parse(response.text.splitlines())

    if not parser.can_fetch(user_agent, PAGE_URL):
        raise PermissionError(
            "robots.txt does not allow this scraper to fetch the target page. "
            "No page download was performed."
        )


def load_html(session: requests.Session) -> tuple[str, str, str, str]:
    """
    Return (html, retrieved_at_utc, sha256, cache_status).
    If the cache exists it is used and NO network request is made.
    For a cached file, retrieved_at_utc is the file's modification time
    (the closest record we have of the original download).
    """
    if HTML_CACHE.exists():
        html = HTML_CACHE.read_text(encoding="utf-8")
        mtime = datetime.fromtimestamp(HTML_CACHE.stat().st_mtime, tz=timezone.utc)
        logger.info("Using cached HTML: %s", HTML_CACHE)
        return html, mtime.isoformat(), sha256_text(html), "cache_used"

    contact_email = CONTACT_EMAIL.strip()
    if not contact_email or contact_email == "your_email@example.com":
        contact_email = input(
            "Enter a contact email for the Wikipedia scraper User-Agent: "
        ).strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact_email):
            raise ValueError(
                "A valid contact email is required for the first Wikipedia download."
            )
        session.headers.update({
            "User-Agent": (
                "Project23-EgyptianUniversitiesDataWrangling/1.0 "
                f"(university-list research scraper; contact: {contact_email})"
            )
        })

    check_robots_permission(session)
    time.sleep(MIN_REQUEST_INTERVAL_SECONDS)

    response = session.get(PAGE_URL, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()

    html = response.text
    retrieved_at = utc_now_iso()  # record time of the real download
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    HTML_CACHE.write_text(html, encoding="utf-8")
    logger.info("Downloaded page and saved cache: %s", HTML_CACHE)
    return html, retrieved_at, sha256_text(html), "downloaded"


def html_change_status(html_hash: str) -> str:
    """
    Compare this HTML hash with the last MANIFEST row for the same cached file.
    Returns: "first_record", "unchanged" or "changed".
    """
    if not MANIFEST_PATH.exists():
        return "first_record"
    manifest = pd.read_csv(MANIFEST_PATH, dtype=str, encoding="utf-8-sig")
    previous = manifest[manifest["file"] == RAW_REF_BASE]
    if previous.empty:
        return "first_record"
    return "unchanged" if previous.iloc[-1]["sha256"] == html_hash else "changed"


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def find_column_index(headers: list[str], candidates: set[str]) -> Optional[int]:
    normalized = [re.sub(r"\s+", " ", h.casefold()).strip() for h in headers]
    for index, heading in enumerate(normalized):
        if heading in candidates:
            return index
    return None


def parse_university_table(table: Tag, section: Optional[str], group: str,
                           source_url: str, table_ref: str) -> list[dict]:
    rows = table.find_all("tr")
    if not rows:
        return []

    header_cells = rows[0].find_all(["th", "td"], recursive=False)
    headers = [clean_visible_text(cell) for cell in header_cells]

    name_index = find_column_index(headers, NAME_HEADERS)
    year_index = find_column_index(headers, YEAR_HEADERS)

    if name_index is None:
        logger.warning("Skipped a table in section %r: no name column in %s",
                       section, headers)
        return []

    records = []
    for row_no, row in enumerate(rows[1:], start=1):
        cells = row.find_all(["th", "td"], recursive=False)
        if len(cells) <= name_index:
            continue

        name_cell = cells[name_index]
        name = clean_visible_text(name_cell)
        if not name or name.casefold() in NAME_HEADERS:
            continue

        year = None
        if year_index is not None and len(cells) > year_index:
            year = extract_year(clean_visible_text(cells[year_index]))

        link = name_cell.find("a", href=True)
        university_url = urljoin(PAGE_URL, link["href"]) if link else source_url

        records.append({
            "name": name,
            "founding_year": year,
            "group": group,
            "section": section or "Unknown",
            "source_url": university_url,
            "raw_ref": f"{table_ref}/row{row_no}",
        })
    return records


def parse_university_list(list_tag: Tag, section: Optional[str], group: str,
                          source_url: str, list_ref: str) -> list[dict]:
    """Fallback for names given as bullet lists. Year only if visible in the item."""
    records = []
    for item_no, item in enumerate(list_tag.find_all("li", recursive=False), start=1):
        name = clean_visible_text(item)
        if not name:
            continue
        link = item.find("a", href=True)
        university_url = urljoin(PAGE_URL, link["href"]) if link else source_url
        records.append({
            "name": name,
            "founding_year": extract_year(name),
            "group": group,
            "section": section or "Unknown",
            "source_url": university_url,
            "raw_ref": f"{list_ref}/item{item_no}",
        })
    return records


def scrape_universities(html: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Walk headings, tables and lists in document order and carry the current
    section and group forward to each following table/list.

    Wikipedia wraps each section in a <section> element (and headings in
    <div class="mw-heading">), so headings and tables are NOT direct children
    of the content div. We therefore search the whole content tree and skip
    any table or list that sits inside another table or list.

    Returns (universities, rejected_duplicates).
    """
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one("div.mw-parser-output")
    if content is None:
        raise RuntimeError(
            "Could not find Wikipedia's article content container "
            "(div.mw-parser-output). The page HTML may have changed."
        )

    records: list[dict] = []
    current_section: Optional[str] = None
    current_group = "Unknown"
    headings_seen: list[tuple[str, str]] = []
    tables_processed = 0
    lists_processed = 0

    for element in content.find_all(["h2", "h3", "h4", "table", "ul", "ol"]):
        if element.name in {"h2", "h3", "h4"}:
            text = clean_visible_text(element)
            current_section = text
            found = group_from_section(text)
            if element.name == "h2":
                # A new top-level section always resets the group
                # (e.g. "References" -> Unknown).
                current_group = found
            elif found != "Unknown":
                current_group = found
            # An unrecognised h3/h4 (a city, a letter...) keeps the parent group.
            headings_seen.append((element.name, text))
            logger.debug("Heading %s %r -> group %s", element.name, text, current_group)
            continue

        # Skip anything nested inside a table or list: it is already handled
        # by its outer table/list (avoids counting the same rows twice).
        if has_ancestor(element, {"table", "ul", "ol"}):
            continue

        if element.name == "table":
            tables_processed += 1
            records.extend(parse_university_table(
                element, current_section, current_group, PAGE_URL,
                table_ref=f"{RAW_REF_BASE}#table{tables_processed}"))
        elif current_group != "Unknown":
            # Lists only inside recognised group sections (skips References etc.).
            lists_processed += 1
            records.extend(parse_university_list(
                element, current_section, current_group, PAGE_URL,
                list_ref=f"{RAW_REF_BASE}#list{lists_processed}"))

    logger.info("Headings seen: %d | top-level tables processed: %d | lists processed: %d",
                len(headings_seen), tables_processed, lists_processed)
    logger.debug("Headings: %s", headings_seen)

    # Conservative fallback: only if the document-order walk found nothing.
    if not records:
        logger.warning("No records from document-order walk; using table fallback.")
        for n, table in enumerate(content.select("table.wikitable"), start=1):
            prev = table.find_previous(["h2", "h3", "h4"])
            section = clean_visible_text(prev) if prev else None
            records.extend(parse_university_table(
                table, section, group_from_section(section), PAGE_URL,
                table_ref=f"{RAW_REF_BASE}#fallback{n}"))

    df = pd.DataFrame(records, columns=OUTPUT_COLUMNS)
    if df.empty:
        raise RuntimeError(
            "No universities were extracted. Check the page structure and "
            "the table headers before accepting an empty output."
        )

    df["name"] = df["name"].astype(str).str.strip()
    df = df[df["name"].ne("")].reset_index(drop=True)

    # Duplicate names: keep the first occurrence, SAVE the others as rejected.
    dup_mask = df.duplicated(subset=["name"], keep="first")
    rejected = df[dup_mask].copy()
    if not rejected.empty:
        first_section = df[~dup_mask].set_index("name")["section"]
        rejected["reject_reason"] = rejected["name"].map(
            lambda n: f"duplicate_name; first kept in section '{first_section.get(n)}'"
        )
        rejected["step"] = "scraping_dedup"
    else:
        rejected = pd.DataFrame(columns=OUTPUT_COLUMNS + ["reject_reason", "step"])
    df = df[~dup_mask].reset_index(drop=True)

    df["founding_year"] = pd.to_numeric(df["founding_year"], errors="coerce").astype("Int64")

    return df, rejected


# --------------------------------------------------------------------------
# Manifest
# --------------------------------------------------------------------------
def update_manifest(retrieved_at: str, html_hash: str, row_count: int,
                    cache_status: str) -> None:
    """Append to the shared data/raw/MANIFEST.csv (never overwrite other members' rows).
    A row is added only if this file+hash is not already listed."""
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    new_row = {
        "file": RAW_REF_BASE,
        "source_url": PAGE_URL,
        "retrieved_at_utc": retrieved_at,
        "sha256": html_hash,
        "rows": row_count,
        "notes": (
            f"cache_status={cache_status}; scraper=Member3; rows=universities extracted"
            + ("; retrieved_at taken from cache file mtime" if cache_status == "cache_used" else "")
        ),
    }

    if MANIFEST_PATH.exists():
        manifest = pd.read_csv(MANIFEST_PATH, dtype=str, encoding="utf-8-sig")
        already = (
            (manifest.get("file") == new_row["file"])
            & (manifest.get("sha256") == new_row["sha256"])
        ).any()
        if already:
            logger.info("Manifest already lists this file/hash; not duplicated.")
            return
        manifest = pd.concat([manifest, pd.DataFrame([new_row])], ignore_index=True)
    else:
        manifest = pd.DataFrame([new_row], columns=MANIFEST_COLUMNS)

    manifest.to_csv(MANIFEST_PATH, index=False, encoding="utf-8-sig")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)sZ %(levelname)s %(name)s: %(message)s",
    )
    logging.Formatter.converter = time.gmtime  # timestamps in UTC

    for d in (RAW_DIR, INTERIM_DIR, REJECTED_DIR, MANIFEST_PATH.parent):
        d.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    html, retrieved_at, html_hash, cache_status = load_html(session)

    html_status = html_change_status(html_hash)
    if html_status == "changed":
        logger.warning("HTML differs from the last MANIFEST record for this file; "
                       "a new row will be added.")
    else:
        logger.info("HTML check against MANIFEST: %s", html_status)

    universities, rejected = scrape_universities(html)
    universities.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    if not rejected.empty:
        rejected.to_csv(REJECTED_CSV, index=False, encoding="utf-8-sig")
    elif REJECTED_CSV.exists():
        REJECTED_CSV.unlink()

    update_manifest(retrieved_at, html_hash, len(universities), cache_status)

    missing_years = int(universities["founding_year"].isna().sum())
    unknown_groups = int(universities["group"].eq("Unknown").sum())

    logger.info("Universities extracted: %d", len(universities))
    logger.info("Rejected duplicates: %d", len(rejected))
    logger.info("Missing founding year: %d", missing_years)
    logger.info("Unknown group: %d", unknown_groups)
    logger.info("Group counts: %s", universities["group"].value_counts().to_dict())
    if unknown_groups == len(universities):
        logger.warning(
            "ALL rows have group=Unknown - check section headings against SECTION_GROUPS."
        )
    logger.info("CSV: %s | Cache: %s | Manifest: %s", OUTPUT_CSV, HTML_CACHE, MANIFEST_PATH)


if __name__ == "__main__":
    main()
