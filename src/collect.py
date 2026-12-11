"""OpenAlex and Crossref collection (online) and extraction from raw pages (offline) (Member 2)."""
import hashlib
import json
import os

from .api import CollectionError, public_url
from .common import WORK_COLUMNS, read_rows, write_csv
from .files import latest_run, read_raw_json, save_run_record, save_snapshot, stamp
from .logging_utils import get_logger

OPENALEX_FIELDS = ("id,doi,title,publication_date,type,authorships,abstract_inverted_index,"
                   "cited_by_count,topics,primary_location")
CROSSREF_FIELDS = ("DOI,title,author,published,published-print,published-online,issued,type,"
                   "publisher,is-referenced-by-count,abstract")
CROSSREF_TYPES = {"article": "journal-article", "review": "journal-article"}


def university_rors(ctx):
    return [row["ror_id"] for row in read_rows(ctx.interim("ror_universities.csv"))]


def chunks(items, size):
    for start in range(0, len(items), size):
        yield items[start:start + size]


# ---------------------------------------------------------------- OpenAlex
def openalex_params(ctx, rors, year):
    scope = ctx.config["scope"]
    return {
        "filter": f"authorships.institutions.ror:{'|'.join(rors)},publication_year:{year},type:{'|'.join(scope['work_types'])}",
        "select": OPENALEX_FIELDS,
        "per_page": ctx.config["collection"]["openalex_per_page"],
        "api_key": os.environ.get("OPENALEX_API_KEY", ""),
    }


def estimate(ctx, client):
    """Ask only for result counts (one cheap request per year) before a full collection."""
    totals = {}
    for year in ctx.years():
        total = 0
        for group in chunks(university_rors(ctx), 100):
            params = openalex_params(ctx, group, year)
            params["per_page"] = 1
            total += client.get_json(ctx.config["sources"]["openalex_url"], params)["meta"]["count"]
        totals[year] = total
    return totals


def fetch_pages(ctx, client, source, url, params, name, items_of, next_cursor_of, total_of, limit=0,
                cursor_must_change=True):
    """Follow cursor paging; save each response before using it. Returns (files, fetched, total)."""
    files, fetched, total, cursor, seen, page = [], 0, None, "*", set(), 0
    while True:
        if cursor_must_change and cursor in seen:
            raise CollectionError(f"{source}: repeated cursor")
        seen.add(cursor)
        response = client.get(url, dict(params, cursor=cursor))
        try:
            body = response.json()
            items = items_of(body)
        except (ValueError, KeyError, TypeError) as error:
            raise CollectionError(f"{source}: unexpected response") from error
        page += 1
        total = total_of(body) if total is None else total
        relative = f"data/raw/{source}/{name}_p{page:05d}__{stamp()}.json.gz"
        files.append(save_snapshot(ctx.root, relative, response.content, public_url(response.url), len(items),
                                   f"{source} {name} page {page}", compress=True))
        fetched += len(items)
        cursor = next_cursor_of(body)
        if not items or not cursor or fetched >= total or (limit and fetched >= limit):
            return files, fetched, total


def collect_openalex(ctx, client, sample=0):
    if not os.environ.get("OPENALEX_API_KEY"):
        raise CollectionError("Set OPENALEX_API_KEY (free key from openalex.org/settings/api) in .env")
    files, status, error, reported = [], "complete", "", {}
    try:
        for year in ctx.years():
            for index, group in enumerate(chunks(university_rors(ctx), 100), start=1):
                params = openalex_params(ctx, group, year)
                if sample:
                    params["per_page"] = sample
                pages, fetched, total = fetch_pages(
                    ctx, client, "openalex", ctx.config["sources"]["openalex_url"], params, f"works_{year}_g{index}",
                    lambda b: b["results"], lambda b: b["meta"].get("next_cursor"), lambda b: b["meta"]["count"], sample)
                files += pages
                reported[f"{year}_g{index}"] = {"reported": total, "fetched": fetched}
                get_logger().info("openalex year=%s fetched=%d reported=%d", year, fetched, total)
                if sample:
                    status = "sample"
                    break
                if fetched < total:
                    status = "partial"
            if sample:
                break
    except CollectionError as problem:
        status, error = "partial", str(problem)
    save_run_record(ctx.root, "openalex", {
        "status": status, "error": error, "files": files,
        "counts": reported, "years": ctx.years(), "work_types": ctx.config["scope"]["work_types"],
        "source_url": ctx.config["sources"]["openalex_url"],
    })
    if error:
        raise CollectionError(f"OpenAlex collection is partial: {error}")


# ---------------------------------------------------------------- Crossref
def crossref_params(ctx, filters):
    return {"filter": ",".join(filters), "select": CROSSREF_FIELDS,
            "rows": ctx.config["collection"]["crossref_rows"], "mailto": os.environ.get("CONTACT_EMAIL", "")}


def lookup_dois(ctx):
    """OpenAlex DOIs to enrich, picked in a reproducible order (SHA-1 of the DOI)."""
    from .cleaning import normalize_doi
    run = latest_run(ctx.root, "openalex")
    dois = set()
    for relative in run["files"]:
        for item in read_raw_json(ctx.root, relative)["results"]:
            doi = normalize_doi(item.get("doi"))
            if doi and "," not in doi:  # a comma would split the Crossref filter
                dois.add(doi)
    ordered = sorted(dois, key=lambda d: hashlib.sha1(d.encode()).hexdigest())
    limit = ctx.config["collection"]["crossref_lookup_limit"]
    return ordered[:limit] if limit else ordered


def collect_crossref(ctx, client, sample=0):
    """Two documented streams: independent search by affiliation ROR, and DOI lookups."""
    if not os.environ.get("CONTACT_EMAIL"):
        raise CollectionError("Set CONTACT_EMAIL in .env")
    url = ctx.config["sources"]["crossref_url"]
    settings = ctx.config["collection"]
    files, independent_files, status, error = [], [], "complete", ""
    paging = (lambda b: b["message"]["items"], lambda b: b["message"].get("next-cursor"),
              lambda b: b["message"]["total-results"])
    types = sorted({CROSSREF_TYPES.get(t, t) for t in ctx.config["scope"]["work_types"]})
    try:
        for year in ctx.years():
            for index, group in enumerate(chunks(university_rors(ctx), settings["crossref_ror_chunk"]), start=1):
                filters = [f"ror-id:{ror}" for ror in group] + [f"type:{t}" for t in types] + [
                    f"from-pub-date:{year}-01-01", f"until-pub-date:{year}-12-31"]
                params = crossref_params(ctx, filters)
                if sample:
                    params["rows"] = sample
                pages, fetched, total = fetch_pages(ctx, client, "crossref", url, params, f"ror_{year}_g{index}",
                                                    *paging, limit=sample, cursor_must_change=False)
                files += pages
                independent_files += pages
                get_logger().info("crossref independent year=%s group=%d fetched=%d reported=%d", year, index, fetched, total)
                if sample:
                    break
                if fetched < total:
                    status = "partial"
            if sample:
                break
        dois = lookup_dois(ctx)
        if sample:
            dois, status = dois[:sample], "sample"
        for number, batch in enumerate(chunks(dois, settings["crossref_lookup_batch"]), start=1):
            params = crossref_params(ctx, [f"doi:{doi}" for doi in batch])
            params["rows"] = len(batch)
            response = client.get(url, params)
            items = response.json()["message"]["items"]
            relative = f"data/raw/crossref/lookup_b{number:05d}__{stamp()}.json.gz"
            files.append(save_snapshot(ctx.root, relative, response.content, public_url(response.url)[:500], len(items),
                                       f"crossref DOI lookup batch {number}, {len(batch)} DOIs asked", compress=True))
    except (CollectionError, ValueError, KeyError) as problem:
        status, error = "partial", str(problem)
    save_run_record(ctx.root, "crossref", {
        "status": status, "error": error, "files": files, "independent_files": independent_files,
        "years": ctx.years(), "lookup_limit": settings["crossref_lookup_limit"], "source_url": url,
    })
    if error:
        raise CollectionError(f"Crossref collection is partial: {error}")


# ---------------------------------------------------------------- extraction (offline)
def openalex_row(item, raw_ref):
    authors, institutions, countries = [], [], set()
    for a_index, authorship in enumerate(item.get("authorships") or []):
        authors.append((authorship.get("author") or {}).get("display_name") or authorship.get("raw_author_name") or "")
        countries.update(c for c in authorship.get("countries") or [] if c)
        for i_index, institution in enumerate(authorship.get("institutions") or []):
            institutions.append({
                "locator": f"/authorships/{a_index}/institutions/{i_index}", "id": institution.get("id"),
                "name": institution.get("display_name"), "ror": institution.get("ror"),
                "country_code": institution.get("country_code"),
            })
            if institution.get("country_code"):
                countries.add(institution["country_code"])
    source = ((item.get("primary_location") or {}).get("source") or {})
    return {
        "source": "openalex", "source_id": item.get("id"), "doi": item.get("doi"), "title": item.get("title"),
        "raw_date": json.dumps(item.get("publication_date")) if item.get("publication_date") else None,
        "work_type": item.get("type"), "authorships": authors, "institutions": institutions,
        "countries": sorted(countries), "abstract_inverted_index": item.get("abstract_inverted_index"),
        "citation_count": item.get("cited_by_count"),
        "topics": [t.get("display_name") for t in item.get("topics") or []],
        "publisher": source.get("host_organization_name"), "raw_ref": raw_ref,
    }


def crossref_row(item, raw_ref, ror_countries):
    authors, institutions, countries = [], [], set()
    for a_index, author in enumerate(item.get("author") or []):
        authors.append(" ".join(p for p in [author.get("given"), author.get("family")] if p) or author.get("name", ""))
        for i_index, affiliation in enumerate(author.get("affiliation") or []):
            ror = next((i.get("id") for i in affiliation.get("id") or [] if str(i.get("id-type", "")).upper() == "ROR"), None)
            country = ror_countries.get(ror)
            institutions.append({"locator": f"/author/{a_index}/affiliation/{i_index}", "id": None,
                                 "name": affiliation.get("name"), "ror": ror, "country_code": country})
            if country:
                countries.add(country)
    date = next((item[key] for key in ("published", "published-online", "published-print", "issued")
                 if (item.get(key) or {}).get("date-parts")), None)
    title = item.get("title") or []
    return {
        "source": "crossref", "source_id": item.get("DOI"), "doi": item.get("DOI"),
        "title": title[0] if title else None,
        "raw_date": json.dumps({"date-parts": date["date-parts"]}) if date else None,
        "work_type": item.get("type"), "authorships": authors, "institutions": institutions,
        "countries": sorted(countries),
        # Crossref abstracts are plain (JATS) text, not word positions.
        "abstract_inverted_index": json.dumps(item["abstract"], ensure_ascii=False) if item.get("abstract") else None,
        "citation_count": item.get("is-referenced-by-count"), "topics": [],
        "publisher": item.get("publisher"), "raw_ref": raw_ref,
    }


def extract_works(ctx):
    """Stage: every saved API page -> one row per raw record (14 contract columns)."""
    from .join_audit import lookup, record_lookups

    country_rows = read_rows(ctx.interim("ror_countries.csv"))
    ror_countries = {r["ror_id"]: r["country_code"] for r in country_rows}
    openalex = []
    for relative in latest_run(ctx.root, "openalex")["files"]:
        for position, item in enumerate(read_raw_json(ctx.root, relative)["results"]):
            openalex.append(openalex_row(item, f"{relative}#/results/{position}"))
    crossref_run = latest_run(ctx.root, "crossref")
    independent = set(crossref_run.get("independent_files", []))
    crossref, streams = [], []
    for relative in crossref_run["files"]:
        for position, item in enumerate(read_raw_json(ctx.root, relative)["message"]["items"]):
            raw_ref = f"{relative}#/message/items/{position}"
            crossref.append(crossref_row(item, raw_ref, ror_countries))
            streams.append({"raw_ref": raw_ref, "stream": "independent" if relative in independent else "lookup"})
    write_csv(ctx.interim("openalex_works.csv"), openalex, WORK_COLUMNS)
    write_csv(ctx.interim("crossref_works.csv"), crossref, WORK_COLUMNS)
    write_csv(ctx.interim("crossref_streams.csv"), streams, ["raw_ref", "stream"])
    affiliations = [item["ror"] for work in crossref for item in work["institutions"]]
    record_lookups(ctx, "extract", lookup("Crossref affiliation country", ("Crossref extracted affiliations", "ror_countries.csv"),
        "affiliation.ror → ror_id", affiliations, [r["ror_id"] for r in country_rows], len(affiliations),
        missing="Keep affiliation with an empty country", duplicates="Right ROR IDs checked unique"))
    get_logger().info("extract openalex_rows=%d crossref_rows=%d", len(openalex), len(crossref))
