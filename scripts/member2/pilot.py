"""Run a bounded, isolated live API exploration for Member 2.

The command never writes the official manifest or canonical interim datasets.
Every run gets its own directory under ``demo/member2/pilot_runs``.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Sequence

import pandas as pd
import requests
import yaml

from src.api import (
    ApiPage,
    ApiShapeError,
    crossref_lookup_doi,
    iter_crossref_pages,
    iter_openalex_pages,
)
from src.collect import extract_snapshot_files, save_page_snapshot, write_extract_csv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"


def _request_options(config: dict) -> dict:
    api = config["api"]
    return {
        "timeout_seconds": float(api["timeout_seconds"]),
        "max_retries": int(api["max_retries"]),
        "backoff_seconds": float(api["backoff_seconds"]),
    }


def _save_page(page, root: Path, source: str, query_id: str) -> Path:
    folder = root / "data" / "raw" / source / query_id
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / f"page_{page.page_number:04d}.json"
    save_page_snapshot(
        page,
        destination,
        project_root=root,
        manifest_path=root / "data" / "raw" / "MANIFEST.csv",
        notes=(
            f"member2 bounded pilot; query_id={query_id}; pulled_rows={len(page.items)}; "
            f"terminal={str(page.terminal).lower()}; truncated={str(page.truncated).lower()}"
        ),
    )
    return destination


def run_pilot(
    *,
    ror_ids: Sequence[str],
    years: Sequence[int],
    limit: int,
    approved_bounded_pilot: bool,
    work_types: Sequence[str],
    config_path: Path,
) -> Path:
    max_rors = 5 if approved_bounded_pilot else 2
    max_limit = 1000 if approved_bounded_pilot else 10
    if not ror_ids or len(ror_ids) > max_rors:
        raise ValueError(f"This mode permits 1-{max_rors} ROR IDs")
    if not years or any(year < 2016 or year > 2025 for year in years):
        raise ValueError("Pilot years must be complete years within 2016-2025")
    if not 1 <= limit <= max_limit:
        raise ValueError(f"This mode permits a record cap of 1-{max_limit} per query")

    api_key = os.environ.get("OPENALEX_API_KEY")
    contact_email = os.environ.get("CONTACT_EMAIL")
    if not api_key:
        raise RuntimeError("OPENALEX_API_KEY is required for verified cursor paging")
    if not contact_email or "@" not in contact_email:
        raise RuntimeError("CONTACT_EMAIL is required for Crossref polite access")

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    options = _request_options(config)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = PROJECT_ROOT / "demo" / "member2" / "pilot_runs" / run_id
    (root / "data" / "raw").mkdir(parents=True, exist_ok=False)
    session = requests.Session()

    oa_paths: list[Path] = []
    cr_paths: list[Path] = []
    mappings: list[dict] = []
    request_evidence: list[dict] = []

    for ror_index, ror_id in enumerate(ror_ids, start=1):
        query_id = f"oa_institution_{ror_index:03d}"
        page = next(iter_openalex_pages(
            session,
            endpoint="institutions",
            params={"filter": f"ror:{ror_id}"},
            query_id=query_id,
            api_key=api_key,
            per_page=2,
            max_pages=1,
            max_records=2,
            request_options=options,
        ))
        _save_page(page, root, "openalex", query_id)
        if len(page.items) != 1:
            raise ApiShapeError(f"ROR {ror_id} resolved to {len(page.items)} OpenAlex institutions")
        institution = page.items[0]
        institution_id = institution.get("id")
        if not isinstance(institution_id, str) or not institution_id:
            raise ApiShapeError("OpenAlex institution lookup returned no ID")
        mappings.append({
            "ror_id": ror_id,
            "openalex_institution_id": institution_id,
            "display_name": institution.get("display_name"),
        })
        request_evidence.append({
            "source": "openalex",
            "query_id": query_id,
            "safe_url": page.response.metadata.safe_url,
            "rows": len(page.items),
            "headers": page.response.metadata.headers,
            "bytes": len(page.response.content),
            "elapsed_seconds": page.response.metadata.elapsed_seconds,
        })

        for year in years:
            oa_page_size = min(100 if approved_bounded_pilot else 5, limit)
            filters = [
                f"institutions.id:{institution_id}",
                f"from_publication_date:{year}-01-01",
                f"to_publication_date:{year}-12-31",
            ]
            if work_types:
                filters.append("type:" + "|".join(work_types))
            query_id = f"oa_works_{ror_index:03d}_{year}"
            for page in iter_openalex_pages(
                session,
                params={"filter": ",".join(filters)},
                query_id=query_id,
                api_key=api_key,
                per_page=oa_page_size,
                max_pages=max(1, (limit + oa_page_size - 1) // oa_page_size),
                max_records=limit,
                request_options=options,
            ):
                oa_paths.append(_save_page(page, root, "openalex", query_id))
                request_evidence.append({
                    "source": "openalex",
                    "query_id": query_id,
                    "safe_url": page.response.metadata.safe_url,
                    "rows": len(page.items),
                    "headers": page.response.metadata.headers,
                    "bytes": len(page.response.content),
                    "elapsed_seconds": page.response.metadata.elapsed_seconds,
                    "truncated": page.truncated,
                })

            affiliation_name = institution.get("display_name")
            if isinstance(affiliation_name, str) and affiliation_name.strip():
                query_id = f"cr_affiliation_{ror_index:03d}_{year}"
                cr_cap = min(5, limit)
                cr_page_size = min(2, cr_cap)
                for page in iter_crossref_pages(
                    session,
                    params={
                        "query.affiliation": affiliation_name,
                        "filter": f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31",
                    },
                    query_id=query_id,
                    contact_email=contact_email,
                    rows=cr_page_size,
                    max_pages=max(1, (cr_cap + cr_page_size - 1) // cr_page_size),
                    max_records=cr_cap,
                    request_options=options,
                ):
                    cr_paths.append(_save_page(page, root, "crossref", query_id))
                    request_evidence.append({
                        "source": "crossref",
                        "query_id": query_id,
                        "safe_url": page.response.metadata.safe_url,
                        "rows": len(page.items),
                        "headers": page.response.metadata.headers,
                        "bytes": len(page.response.content),
                        "elapsed_seconds": page.response.metadata.elapsed_seconds,
                        "truncated": page.truncated,
                        "evidence_warning": "query.affiliation candidates require record-level affiliation verification",
                    })

    oa_extract = extract_snapshot_files(oa_paths, source="openalex", project_root=root)
    # DOI enrichment is capped to the first 10 distinct observed DOI values.
    dois = [str(value) for value in oa_extract["doi"].dropna().drop_duplicates().head(10)]
    for doi_index, doi in enumerate(dois, start=1):
        response = crossref_lookup_doi(
            session,
            doi,
            contact_email=contact_email,
            request_options=options,
        )
        if response is None:
            request_evidence.append({
                "source": "crossref",
                "query_id": f"cr_lookup_{doi_index:03d}",
                "lookup": "miss",
            })
            continue
        message = response.data["message"]
        page = ApiPage(
            source="crossref",
            query_id=f"cr_lookup_{doi_index:03d}",
            page_number=1,
            cursor="lookup",
            next_cursor=None,
            items=[message],
            response=response,
            terminal=True,
            truncated=False,
        )
        cr_paths.append(_save_page(page, root, "crossref", page.query_id))
        request_evidence.append({
            "source": "crossref",
            "query_id": page.query_id,
            "lookup": "hit",
            "safe_url": response.metadata.safe_url,
            "rows": 1,
            "headers": response.metadata.headers,
            "bytes": len(response.content),
            "elapsed_seconds": response.metadata.elapsed_seconds,
        })

    cr_extract = extract_snapshot_files(cr_paths, source="crossref", project_root=root)
    interim = root / "data" / "interim"
    interim.mkdir(parents=True)
    write_extract_csv(oa_extract, interim / "openalex_works.csv")
    write_extract_csv(cr_extract, interim / "crossref_works.csv")
    pd.DataFrame(mappings).to_csv(interim / "ror_openalex_mapping.csv", index=False, encoding="utf-8")

    report = {
        "dataset_mode": "pilot",
        "run_id": run_id,
        "scope": {
            "ror_ids": list(ror_ids),
            "years": list(years),
            "work_types": list(work_types),
            "record_cap_per_query": limit,
            "approved_bounded_pilot": approved_bounded_pilot,
        },
        "counts": {
            "openalex_occurrences": len(oa_extract),
            "crossref_occurrences": len(cr_extract),
            "crossref_lookup_candidates": len(dois),
        },
        "ror_openalex_mapping": mappings,
        "requests": request_evidence,
        "limitations": [
            "Crossref affiliation search results are candidates, not automatically proven university records.",
            "Pilot scope is not a global coverage claim or approval for production collection.",
            "Extracts are pre-cleaning occurrences and must go to Member 4 before official integration.",
        ],
    }
    reports = root / "reports"
    reports.mkdir(parents=True)
    (reports / "pilot_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return root


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bounded Member 2 OpenAlex/Crossref pilot")
    parser.add_argument("--ror", action="append", required=True, dest="ror_ids")
    parser.add_argument("--year", action="append", required=True, type=int, dest="years")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--work-type", action="append", default=[])
    parser.add_argument("--approved-bounded-pilot", action="store_true")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    root = run_pilot(
        ror_ids=args.ror_ids,
        years=args.years,
        limit=args.limit,
        approved_bounded_pilot=args.approved_bounded_pilot,
        work_types=args.work_type,
        config_path=args.config,
    )
    print(f"Pilot completed in {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
