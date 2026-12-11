"""Ethical, cached scraper for the Wikipedia list of Egyptian universities (Member 3)."""
import re
from urllib import robotparser
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .api import CollectionError
from .common import write_csv
from .files import latest_run, save_run_record, save_snapshot, stamp
from .logging_utils import get_logger

WIKI_COLUMNS = ["name", "abbreviation", "founding_year", "group", "section", "source_url", "raw_ref"]
GROUP_PATTERNS = [("National", r"\bnational\b"), ("Private", r"\bprivate\b"), ("Public", r"\b(public|state|governmental)\b")]
HEADINGS = ("h2", "h3", "h4")
SKIPPED_CONTAINERS = re.compile(r"^(navbox.*|reflist.*|references|toc)$")


def collect_wikipedia(ctx, client):
    """Download the page once. A later run reuses the cached snapshot and never calls the site."""
    try:
        latest_run(ctx.root, "wikipedia")
        get_logger().info("wikipedia: cached snapshot exists, not downloading again")
        return
    except FileNotFoundError:
        pass
    url = ctx.config["sources"]["wikipedia_url"]
    parts = urlsplit(url)
    robots = robotparser.RobotFileParser()
    robots.parse(client.get(f"{parts.scheme}://{parts.netloc}/robots.txt").text.splitlines())
    if not robots.can_fetch(client.session.headers["User-Agent"], url):
        raise CollectionError("robots.txt does not allow this page")
    response = client.get(url)  # the client waits at least min_delay_seconds between requests
    relative = f"data/raw/wikipedia/universities_in_egypt__{stamp()}.html"
    rows = len(parse_universities(response.content, relative, url))
    save_snapshot(ctx.root, relative, response.content, url, rows, "rows = universities parsed from the page")
    save_run_record(ctx.root, "wikipedia", {"status": "complete", "files": [relative], "source_url": url})


def clean_cell(tag) -> str:
    text = tag.get_text(" ", strip=True)
    text = re.sub(r"\[\s*[^\]]{0,20}\]", "", text)  # footnote markers such as [1] or [note 2]
    return re.sub(r"\s+", " ", text).strip(" *†‡,")


def group_of(text: str) -> str:
    lowered = (text or "").lower()
    found = [group for group, pattern in GROUP_PATTERNS if re.search(pattern, lowered)]
    return found[0] if len(found) == 1 else "Unknown"


def founding_year(text: str):
    match = re.search(r"\b(9\d{2}|1\d{3}|20\d{2})\b", text or "")
    return int(match.group(1)) if match else None


def table_rows(table, section, group, raw_file, table_number, url):
    rows = table.find_all("tr")
    if not rows:
        return []
    headers = [clean_cell(c).lower() for c in rows[0].find_all(["th", "td"])]
    name_col = next((i for i, h in enumerate(headers) if "universit" in h or h == "name"), None)
    if name_col is None:
        return []
    year_col = next((i for i, h in enumerate(headers) if re.search("establish|found|year", h)), None)
    abbr_col = next((i for i, h in enumerate(headers) if re.search("abbrev|acronym", h)), None)
    output = []
    for number, row in enumerate(rows[1:], start=1):
        cells = row.find_all(["th", "td"])
        if len(cells) <= name_col:
            continue
        name = clean_cell(cells[name_col])
        if not name:
            continue
        link = cells[name_col].find("a", href=True)
        has = lambda col: col is not None and col < len(cells)
        output.append({
            "name": name,
            "abbreviation": clean_cell(cells[abbr_col]).strip("-–— ") if has(abbr_col) else "",
            "founding_year": founding_year(clean_cell(cells[year_col])) if has(year_col) else None,
            "group": group, "section": section,
            "source_url": urljoin(url, link["href"]) if link else url,
            "raw_ref": f"{raw_file}#table[{table_number}]/row[{number}]",
        })
    return output


def parse_universities(content: bytes, raw_file: str, url: str):
    """Walk the page in order, remembering the last heading: that heading gives the group."""
    soup = BeautifulSoup(content, "lxml")
    body = soup.select_one("div.mw-parser-output") or soup.body
    universities, headings, last_paragraph, table_number, list_number = [], {}, "", -1, -1
    for element in body.find_all([*HEADINGS, "p", "table", "ul"]):
        if element.find_parent("table") or element.find_parent(class_=SKIPPED_CONTAINERS):
            continue
        if element.name in HEADINGS:
            level = HEADINGS.index(element.name)
            headings = {k: v for k, v in headings.items() if k < level}
            headings[level] = clean_cell(element).replace("[ edit ]", "").strip()
            last_paragraph = ""
            continue
        if element.name == "p":
            last_paragraph = element.get_text(" ", strip=True) or last_paragraph
            continue
        section = " > ".join(headings[k] for k in sorted(headings))
        # Prefer the nearest heading; fall back to the caption, then the sentence above.
        group = next((group_of(headings[k]) for k in sorted(headings, reverse=True)
                      if group_of(headings[k]) != "Unknown"), "Unknown")
        if element.name == "table":
            table_number += 1
            if group == "Unknown" and element.caption:
                group = group_of(clean_cell(element.caption))
            if group == "Unknown":
                group = group_of(last_paragraph)
            universities += table_rows(element, section, group, raw_file, table_number, url)
            last_paragraph = ""
        else:
            list_number += 1
            if group == "Unknown":
                continue
            for number, item in enumerate(element.find_all("li", recursive=False)):
                name = clean_cell(item)
                link = item.find("a", href=True)
                short = re.split(r"\s[-–—(]\s?|\(", name)[0].strip()
                if "universit" in short.lower():
                    universities.append({
                        "name": short, "abbreviation": "", "founding_year": founding_year(name), "group": group,
                        "section": section, "source_url": urljoin(url, link["href"]) if link else url,
                        "raw_ref": f"{raw_file}#list[{list_number}]/item[{number}]",
                    })
    return universities


def parse_wikipedia(ctx):
    """Stage: cached HTML -> wikipedia_universities.csv."""
    run = latest_run(ctx.root, "wikipedia")
    relative = run["files"][0]
    rows = parse_universities((ctx.root / relative).read_bytes(), relative, run["source_url"])
    if not rows:
        raise ValueError("No universities parsed: the page layout changed, update src/scraping.py")
    write_csv(ctx.interim("wikipedia_universities.csv"), rows, WIKI_COLUMNS)
    groups = {g: sum(r["group"] == g for r in rows) for g in ["Public", "National", "Private", "Unknown"]}
    get_logger().info("wikipedia rows=%d groups=%s", len(rows), groups)
