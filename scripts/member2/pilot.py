"""Run a bounded, isolated Member 2 API pilot with offline-replay evidence."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Sequence

import pandas as pd
import requests
import yaml

from src.api import ApiPage, ApiRequestError, crossref_lookup_doi, iter_crossref_pages, iter_openalex_pages
from src.collect import extract_snapshot_files, save_page_snapshot, write_extract_csv
from src.files import sha256_file
from src.output_guard import SyntheticPaths, guarded_output_path, write_demo_outputs


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"
DEFAULT_OUTPUT_BASE = PROJECT_ROOT / "demo" / "member2" / "pilot_runs"
DEFAULT_ELIGIBLE_RORS = PROJECT_ROOT / "data" / "interim" / "ror_universities.csv"
ALLOWED_WORK_TYPES = {"article", "review", "conference-paper", "data-paper", "software-paper"}
ROR_PATTERN = re.compile(r"^https://ror\.org/0[0-9a-hj-km-np-tv-z]{8}$")
MAPPING_COLUMNS = ("ror_id", "openalex_institution_id", "display_name", "status", "reason", "raw_ref")


class AttemptBudgetExceeded(ApiRequestError):
    """The approved shared HTTP-attempt budget was exhausted."""


class BudgetedSession:
    """Count every HTTP attempt, including retries, across every stream."""

    def __init__(self, session: Any, max_attempts: int):
        self._session = session
        self.max_attempts = max_attempts
        self.attempts = 0
        self.stream = "unattributed"
        self.evidence: list[dict[str, Any]] = []

    def set_stream(self, stream: str) -> None:
        self.stream = stream

    def mark_last_attempt(self, *, outcome: str, status: int | None) -> None:
        if not self.evidence or self.evidence[-1]["sequence"] != self.attempts:
            raise RuntimeError("Cannot attribute an HTTP outcome without its attempt")
        self.evidence[-1]["outcome"] = outcome
        self.evidence[-1]["status"] = status

    def get(self, url: str, **kwargs: Any):
        if self.attempts >= self.max_attempts:
            raise AttemptBudgetExceeded("Shared HTTP attempt budget exhausted") from None
        self.attempts += 1
        sequence = self.attempts
        try:
            response = self._session.get(url, **kwargs)
        except Exception as exc:
            self.evidence.append({
                "sequence": sequence,
                "stream": self.stream,
                "outcome": "transport_exception",
                "status": None,
                "category": type(exc).__name__,
            })
            raise
        status = getattr(response, "status_code", None)
        status = int(status) if isinstance(status, int) else None
        self.evidence.append({
            "sequence": sequence,
            "stream": self.stream,
            "outcome": "http_response",
            "status": status,
            "category": None,
        })
        return response


def _request_options(config: dict[str, Any]) -> dict[str, Any]:
    api = config.get("api")
    if not isinstance(api, dict):
        raise ValueError("Config requires api settings")
    return {
        "timeout_seconds": float(api["timeout_seconds"]),
        "max_retries": int(api["max_retries"]),
        "backoff_seconds": float(api["backoff_seconds"]),
    }


def _validate_scope(
    *, ror_ids: Sequence[str], years: Sequence[int], limit: int,
    approved_bounded_pilot: bool, work_types: Sequence[str],
    cr_independent_limit: int, cr_lookup_limit: int,
    max_pages: int, max_http_attempts: int, eligible_rors: set[str],
) -> None:
    max_rors = 5 if approved_bounded_pilot else 2
    max_limit = 1000 if approved_bounded_pilot else 10
    min_limit = 1 if approved_bounded_pilot else 5
    if not ror_ids or len(ror_ids) > max_rors or any(not isinstance(v, str) or not v.strip() for v in ror_ids):
        raise ValueError(f"This mode permits 1-{max_rors} nonblank ROR IDs")
    if len(set(ror_ids)) != len(ror_ids):
        raise ValueError("ROR IDs must be unique")
    if any(ROR_PATTERN.fullmatch(value) is None for value in ror_ids):
        raise ValueError("Pilot ROR IDs must use canonical https://ror.org/0xxxxxxxx form")
    outside = sorted(set(ror_ids) - eligible_rors)
    if outside:
        raise ValueError(f"Pilot ROR IDs are outside the approved eligible list: {outside}")
    if not years or any(year < 2016 or year > 2025 for year in years):
        raise ValueError("Pilot years must be complete years within 2016-2025")
    if not approved_bounded_pilot and len(years) != 1:
        raise ValueError("Tiny pilot requires exactly one complete year")
    if approved_bounded_pilot and len(years) > 2:
        raise ValueError("Bounded pilot permits at most two complete years")
    if not min_limit <= limit <= max_limit:
        raise ValueError(f"This mode permits a total selected OpenAlex cap of {min_limit}-{max_limit}")
    if cr_independent_limit < 0 or cr_lookup_limit < 0:
        raise ValueError("Crossref stream caps cannot be negative")
    if not approved_bounded_pilot and (cr_independent_limit > 5 or cr_lookup_limit > 5):
        raise ValueError("Tiny pilot Crossref caps cannot exceed 5 per stream")
    if max_pages <= 0 or (not approved_bounded_pilot and max_pages > 6):
        raise ValueError("Tiny pilot max_pages must be between 1 and 6")
    if max_http_attempts <= 0 or (not approved_bounded_pilot and max_http_attempts > 30):
        raise ValueError("Tiny pilot HTTP-attempt budget must be between 1 and 30")
    if set(work_types) - ALLOWED_WORK_TYPES:
        raise ValueError("Pilot work types must use the five proposed OpenAlex categories")


def _eligible_ror_ids(path: Path) -> set[str]:
    frame = pd.read_csv(path, dtype="string", keep_default_na=False, encoding="utf-8-sig")
    if "ror_id" not in frame.columns or frame["ror_id"].duplicated().any():
        raise ValueError("Eligible ROR file requires a unique ror_id column")
    values = set(frame["ror_id"].astype(str))
    if not values or any(ROR_PATTERN.fullmatch(value) is None for value in values):
        raise ValueError("Eligible ROR file contains noncanonical IDs")
    return values


def _safe_run_id(value: str) -> bool:
    return bool(value) and all(ch.isalnum() or ch in "_-" for ch in value)


def _page_target(guard: SyntheticPaths, root: Path, source: str, query_id: str, page_number: int) -> Path:
    target = root / "data" / "raw" / source / query_id / f"page_{page_number:04d}.json"
    guarded_output_path(
        target, synthetic=True, project_root=guard.project_root,
        demo_root=root, protected_extra=guard.protected,
    )
    return target


def _save_page(page: ApiPage, root: Path, guard: SyntheticPaths) -> tuple[Path, str]:
    target = _page_target(guard, root, page.source, page.query_id, page.page_number)
    target.parent.mkdir(parents=True, exist_ok=True)
    evidence = save_page_snapshot(
        page, target, project_root=root, allowed_raw_root=root / "data" / "raw",
        manifest_path=root / "data" / "raw" / "MANIFEST.csv",
        notes=(
            f"member2 bounded pilot; query_id={page.query_id}; pulled_rows={len(page.items)}; "
            f"selected_rows={len(page.selected_indexes or ())}; terminal={str(page.terminal).lower()}; "
            f"truncated={str(page.truncated).lower()}"
        ),
    )
    return target, evidence.file


def _request_row(page: ApiPage, *, stream: str) -> dict[str, Any]:
    selected = len(page.selected_indexes or ())
    return {
        "source": page.source, "stream": stream, "query_id": page.query_id,
        "safe_url": page.response.metadata.safe_url, "pulled": len(page.items),
        "selected": selected, "nonselected": len(page.items) - selected,
        "attempts_for_response": page.response.metadata.attempts,
        "headers": page.response.metadata.headers, "bytes": len(page.response.content),
        "elapsed_seconds": page.response.metadata.elapsed_seconds,
        "terminal": page.terminal, "truncated": page.truncated,
    }


def run_pilot(
    *, ror_ids: Sequence[str], years: Sequence[int], limit: int,
    approved_bounded_pilot: bool, work_types: Sequence[str], config_path: Path,
    output_base: Path = DEFAULT_OUTPUT_BASE, cr_independent_limit: int = 2,
    cr_lookup_limit: int = 3, max_pages: int = 6, max_http_attempts: int = 24,
    session: Any | None = None, run_id: str | None = None,
    eligible_ror_path: Path = DEFAULT_ELIGIBLE_RORS,
) -> Path:
    """Execute one approved, globally bounded run and persist replay metadata."""

    eligible_rors = _eligible_ror_ids(Path(eligible_ror_path).resolve())
    _validate_scope(
        ror_ids=ror_ids, years=years, limit=limit,
        approved_bounded_pilot=approved_bounded_pilot, work_types=work_types,
        cr_independent_limit=cr_independent_limit, cr_lookup_limit=cr_lookup_limit,
        max_pages=max_pages, max_http_attempts=max_http_attempts, eligible_rors=eligible_rors,
    )
    config_file = Path(config_path).resolve()
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("Config root must be a mapping")
    options = _request_options(config)
    actual_run_id = run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if not _safe_run_id(actual_run_id):
        raise ValueError("run_id must be a safe UTC-style identifier")
    root = (Path(output_base).resolve() / actual_run_id).resolve()
    guard = SyntheticPaths.from_config(PROJECT_ROOT, config_file, root)
    fixed = guard.preflight({
        "manifest": root / "data" / "raw" / "MANIFEST.csv",
        "selection": root / "data" / "raw" / "selection.json",
        "oa_extract": root / "data" / "interim" / "openalex_works.csv",
        "cr_extract": root / "data" / "interim" / "crossref_works.csv",
        "crosswalk": root / "data" / "interim" / "ror_openalex_mapping.csv",
        "report": root / "reports" / "pilot_report.json",
    })
    if root.exists():
        raise FileExistsError(root)
    api_key = os.environ.get("OPENALEX_API_KEY")
    contact_email = os.environ.get("CONTACT_EMAIL")
    if not api_key:
        raise RuntimeError("OPENALEX_API_KEY is required for verified cursor paging")
    if not contact_email or "@" not in contact_email:
        raise RuntimeError("CONTACT_EMAIL is required for Crossref polite access")

    (root / "data" / "raw").mkdir(parents=True, exist_ok=False)
    oa_paths: list[Path] = []
    cr_independent_paths: list[Path] = []
    cr_lookup_paths: list[Path] = []
    selections: dict[str, list[int]] = {}
    inventory: list[dict[str, Any]] = []
    mappings: list[dict[str, Any]] = []
    requests_evidence: list[dict[str, Any]] = []
    streams: dict[str, dict[str, int]] = {
        "openalex_works": {"pulled": 0, "selected": 0, "pages": 0, "extracted": 0, "extraction_rejected": 0},
        "crossref_independent": {"pulled": 0, "selected": 0, "pages": 0, "extracted": 0, "extraction_rejected": 0},
        "crossref_doi_lookup": {"pulled": 0, "hits": 0, "misses": 0, "selected": 0, "extracted": 0, "extraction_rejected": 0},
        "ror_lookup": {"pulled": 0, "matched": 0, "missing": 0, "ambiguous": 0, "pages": 0},
    }
    budgeted = BudgetedSession(session or requests.Session(), max_http_attempts)
    coverage_limits: list[dict[str, str]] = []
    status = "complete"
    failure: dict[str, str] | None = None
    current_stream = "ror_lookup"
    current_stage = "collection"

    try:
        for ror_index, ror_id in enumerate(ror_ids, start=1):
            current_stream = "ror_lookup"
            current_stage = "collection"
            budgeted.set_stream(current_stream)
            query_id = f"oa_institution_{ror_index:03d}"
            page = next(iter_openalex_pages(
                budgeted, endpoint="institutions", params={"filter": f"ror:{ror_id}"},
                query_id=query_id, api_key=api_key, per_page=2, max_pages=1,
                max_records=2, request_options=options,
            ))
            _, relative = _save_page(page, root, guard)
            lookup_path = root / relative
            inventory.append({
                "file": relative, "source": "openalex", "stream": "ror_lookup",
                "sha256": sha256_file(lookup_path), "pulled": len(page.items),
                "selected_indexes": list(page.selected_indexes or ()), "extract": False,
                "envelope": "openalex_list",
            })
            streams["ror_lookup"]["pages"] += 1
            streams["ror_lookup"]["pulled"] += len(page.items)
            requests_evidence.append(_request_row(page, stream="ror_lookup"))
            lookup_ref = json.dumps({"file": relative, "locator": "/results"}, sort_keys=True, separators=(",", ":"))
            if len(page.items) == 0:
                streams["ror_lookup"]["missing"] += 1
                mappings.append({"ror_id": ror_id, "openalex_institution_id": None, "display_name": None,
                                 "status": "unmatched", "reason": "no_match", "raw_ref": lookup_ref})
                continue
            if len(page.items) != 1:
                streams["ror_lookup"]["ambiguous"] += 1
                mappings.append({"ror_id": ror_id, "openalex_institution_id": None, "display_name": None,
                                 "status": "ambiguous", "reason": f"{len(page.items)}_matches", "raw_ref": lookup_ref})
                continue
            institution = page.items[0]
            institution_id = institution.get("id")
            if not isinstance(institution_id, str) or not institution_id.strip():
                raise ValueError("OpenAlex institution lookup returned no ID")
            streams["ror_lookup"]["matched"] += 1
            mappings.append({
                "ror_id": ror_id, "openalex_institution_id": institution_id,
                "display_name": institution.get("display_name"), "status": "matched", "reason": None,
                "raw_ref": json.dumps({"file": relative, "locator": "/results/0", "source_id": institution_id},
                                      sort_keys=True, separators=(",", ":")),
            })

            for year in years:
                remaining_oa = limit - streams["openalex_works"]["selected"]
                if remaining_oa <= 0:
                    break
                filters = [f"institutions.id:{institution_id}", f"from_publication_date:{year}-01-01",
                           f"to_publication_date:{year}-12-31"]
                if work_types:
                    filters.append("type:" + "|".join(work_types))
                query_id = f"oa_works_{ror_index:03d}_{year}"
                current_stream = "openalex_works"
                current_stage = "collection"
                budgeted.set_stream(current_stream)
                for work_page in iter_openalex_pages(
                    budgeted, params={"filter": ",".join(filters)}, query_id=query_id,
                    api_key=api_key, per_page=min(2 if not approved_bounded_pilot else 100, max(1, remaining_oa)),
                    max_pages=max_pages, max_records=remaining_oa, request_options=options,
                ):
                    saved, relative = _save_page(work_page, root, guard)
                    oa_paths.append(saved)
                    selections[relative] = list(work_page.selected_indexes or ())
                    inventory.append({
                        "file": relative, "source": "openalex", "stream": "openalex_works",
                        "sha256": sha256_file(saved), "pulled": len(work_page.items),
                        "selected_indexes": list(work_page.selected_indexes or ()), "extract": True,
                        "envelope": "openalex_list",
                    })
                    requests_evidence.append(_request_row(work_page, stream="openalex_works"))
                    streams["openalex_works"]["pulled"] += len(work_page.items)
                    streams["openalex_works"]["selected"] += len(work_page.selected_indexes or ())
                    streams["openalex_works"]["pages"] += 1
                    if work_page.truncated:
                        coverage_limits.append({
                            "stream": current_stream, "query_id": work_page.query_id,
                            "reason": "collection_cap_with_continuation",
                        })
                    elif "next_cursor" not in work_page.response.data["meta"]:
                        coverage_limits.append({
                            "stream": current_stream, "query_id": work_page.query_id,
                            "reason": "missing_continuation_indicator",
                        })

                remaining_cr = cr_independent_limit - streams["crossref_independent"]["selected"]
                affiliation_name = institution.get("display_name")
                if remaining_cr > 0 and isinstance(affiliation_name, str) and affiliation_name.strip():
                    query_id = f"cr_affiliation_{ror_index:03d}_{year}"
                    current_stream = "crossref_independent"
                    current_stage = "collection"
                    budgeted.set_stream(current_stream)
                    for cr_page in iter_crossref_pages(
                        budgeted,
                        params={"query.affiliation": affiliation_name,
                                "filter": f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"},
                        query_id=query_id, contact_email=contact_email, rows=min(2, remaining_cr),
                        max_pages=max_pages, max_records=remaining_cr, request_options=options,
                    ):
                        saved, relative = _save_page(cr_page, root, guard)
                        cr_independent_paths.append(saved)
                        selections[relative] = list(cr_page.selected_indexes or ())
                        inventory.append({
                            "file": relative, "source": "crossref", "stream": "crossref_independent",
                            "sha256": sha256_file(saved), "pulled": len(cr_page.items),
                            "selected_indexes": list(cr_page.selected_indexes or ()), "extract": True,
                            "envelope": "crossref_list",
                        })
                        evidence = _request_row(cr_page, stream="crossref_independent")
                        evidence["evidence_warning"] = "Affiliation query candidates require record-level verification"
                        requests_evidence.append(evidence)
                        streams["crossref_independent"]["pulled"] += len(cr_page.items)
                        streams["crossref_independent"]["selected"] += len(cr_page.selected_indexes or ())
                        streams["crossref_independent"]["pages"] += 1
                        if cr_page.truncated:
                            coverage_limits.append({
                                "stream": current_stream, "query_id": cr_page.query_id,
                                "reason": "collection_cap_with_continuation",
                            })
                        elif (
                            len(cr_page.items) >= min(2, remaining_cr)
                            and "next-cursor" not in cr_page.response.data["message"]
                        ):
                            coverage_limits.append({
                                "stream": current_stream, "query_id": cr_page.query_id,
                                "reason": "missing_continuation_indicator",
                            })

        if coverage_limits or streams["openalex_works"]["selected"] < limit:
            status = "partial"
        current_stream = "openalex_works"
        current_stage = "extraction"
        oa_extract = extract_snapshot_files(oa_paths, source="openalex", project_root=root, selections=selections)
        streams["openalex_works"]["extracted"] = len(oa_extract)
        streams["openalex_works"]["extraction_rejected"] = 0
        dois = [str(value) for value in oa_extract["doi"].dropna().drop_duplicates().head(cr_lookup_limit)]
        for doi_index, doi in enumerate(dois, start=1):
            current_stream = "crossref_doi_lookup"
            current_stage = "collection"
            budgeted.set_stream(current_stream)
            attempts_before = budgeted.attempts
            response = crossref_lookup_doi(budgeted, doi, contact_email=contact_email, request_options=options)
            query_id = f"cr_lookup_{doi_index:03d}"
            if response is None:
                streams["crossref_doi_lookup"]["misses"] += 1
                requests_evidence.append({"source": "crossref", "stream": "crossref_doi_lookup",
                                          "query_id": query_id, "lookup": "miss",
                                          "attempts": budgeted.attempts - attempts_before})
                continue
            lookup_page = ApiPage(
                source="crossref", query_id=query_id, page_number=1, cursor="lookup",
                next_cursor=None, items=[response.data["message"]], response=response,
                terminal=True, truncated=False, selected_indexes=(0,),
            )
            saved, relative = _save_page(lookup_page, root, guard)
            cr_lookup_paths.append(saved)
            selections[relative] = [0]
            inventory.append({
                "file": relative, "source": "crossref", "stream": "crossref_doi_lookup",
                "sha256": sha256_file(saved), "pulled": 1, "selected_indexes": [0],
                "extract": True, "envelope": "crossref_lookup",
            })
            streams["crossref_doi_lookup"]["hits"] += 1
            streams["crossref_doi_lookup"]["pulled"] += 1
            streams["crossref_doi_lookup"]["selected"] += 1
            requests_evidence.append(_request_row(lookup_page, stream="crossref_doi_lookup"))

        current_stream = "crossref_independent"
        current_stage = "extraction"
        cr_independent_extract = extract_snapshot_files(
            cr_independent_paths, source="crossref", project_root=root, selections=selections
        )
        streams["crossref_independent"]["extracted"] = streams["crossref_independent"]["selected"]
        streams["crossref_independent"]["extraction_rejected"] = 0
        current_stream = "crossref_doi_lookup"
        cr_lookup_extract = extract_snapshot_files(
            cr_lookup_paths, source="crossref", project_root=root, selections=selections
        )
        streams["crossref_doi_lookup"]["extracted"] = streams["crossref_doi_lookup"]["selected"]
        streams["crossref_doi_lookup"]["extraction_rejected"] = 0
        cr_extract = pd.concat([cr_independent_extract, cr_lookup_extract], ignore_index=True)
        current_stage = "publication"
        (root / "data" / "interim").mkdir(parents=True, exist_ok=True)
        write_extract_csv(oa_extract, fixed["oa_extract"])
        write_extract_csv(cr_extract, fixed["cr_extract"])
    except Exception as exc:
        status = "failed"
        failure = {
            "category": type(exc).__name__,
            "reason": str(exc),
            "stage": current_stage,
            "stream": current_stream,
        }
        raise
    finally:
        if len(budgeted.evidence) != budgeted.attempts:
            raise RuntimeError("HTTP attempt evidence does not reconcile with the shared budget")
        for stream in streams.values():
            stream["attempts"] = 0
            stream["successful_attempts"] = 0
            stream["failed_attempts"] = 0
        for attempt in budgeted.evidence:
            stream_name = str(attempt["stream"])
            if stream_name not in streams:
                raise RuntimeError("HTTP attempt was not attributed to a known pilot stream")
            stream = streams[stream_name]
            stream["attempts"] += 1
            if attempt["outcome"] == "success":
                stream["successful_attempts"] += 1
            else:
                stream["failed_attempts"] += 1
        for name in ("openalex_works", "crossref_independent", "crossref_doi_lookup"):
            stream = streams[name]
            stream["nonselected"] = max(0, stream["pulled"] - stream["selected"])
            stream["rejected"] = stream["extraction_rejected"]
            stream["unprocessed"] = max(
                0, stream["selected"] - stream["extracted"] - stream["rejected"]
            )
            stream["accounting_complete"] = int(
                stream["pulled"] == stream["selected"] + stream["nonselected"]
                and stream["selected"] == stream["extracted"] + stream["rejected"] + stream["unprocessed"]
            )
        report = {
            "dataset_mode": "pilot", "run_id": actual_run_id, "status": status, "failure": failure,
            "coverage_limits": coverage_limits,
            "scope": {
                "ror_ids": list(ror_ids), "years": list(years), "work_types": list(work_types),
                "openalex_selected_total_cap": limit,
                "crossref_independent_selected_cap": cr_independent_limit,
                "crossref_doi_lookup_cap": cr_lookup_limit, "max_pages_per_query": max_pages,
                "max_http_attempts_shared": max_http_attempts,
                "approved_bounded_pilot": approved_bounded_pilot,
            },
            "http_attempts_used": budgeted.attempts, "http_attempts": budgeted.evidence, "streams": streams,
            "ror_openalex_mapping": mappings, "requests": requests_evidence,
            "limitations": [
                "Crossref affiliation search results are candidates, not automatically proven university records.",
                "Pilot scope is not a global coverage claim or approval for production collection.",
                "Extracts are pre-cleaning occurrences and must go to Member 4 before official integration.",
            ],
        }
        write_demo_outputs(
            {"selection": fixed["selection"], "crosswalk": fixed["crosswalk"], "report": fixed["report"]},
            {
                "selection": json.dumps({"version": 2, "files": inventory}, indent=2, sort_keys=True) + "\n",
                "crosswalk": pd.DataFrame(mappings, columns=MAPPING_COLUMNS),
                "report": json.dumps(report, indent=2, sort_keys=True) + "\n",
            },
        )
    return root


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bounded Member 2 OpenAlex/Crossref pilot")
    parser.add_argument("--ror", action="append", required=True, dest="ror_ids")
    parser.add_argument("--year", action="append", required=True, type=int, dest="years")
    parser.add_argument("--limit", type=int, default=5, help="Total selected OpenAlex records across the run")
    parser.add_argument("--work-type", action="append", default=[])
    parser.add_argument("--cr-independent-limit", type=int, default=2)
    parser.add_argument("--cr-lookup-limit", type=int, default=3)
    parser.add_argument("--max-pages", type=int, default=6)
    parser.add_argument("--max-http-attempts", type=int, default=24)
    parser.add_argument("--approved-bounded-pilot", action="store_true")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-base", type=Path, default=DEFAULT_OUTPUT_BASE)
    parser.add_argument("--eligible-ror-file", type=Path, default=DEFAULT_ELIGIBLE_RORS)
    args = parser.parse_args(argv)
    root = run_pilot(
        ror_ids=args.ror_ids, years=args.years, limit=args.limit,
        approved_bounded_pilot=args.approved_bounded_pilot, work_types=args.work_type,
        config_path=args.config, output_base=args.output_base,
        cr_independent_limit=args.cr_independent_limit, cr_lookup_limit=args.cr_lookup_limit,
        max_pages=args.max_pages, max_http_attempts=args.max_http_attempts,
        eligible_ror_path=args.eligible_ror_file,
    )
    print(f"Pilot completed in {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
