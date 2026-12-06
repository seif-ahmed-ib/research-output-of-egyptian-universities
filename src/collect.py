"""Acquisition evidence and offline extraction for Member 2.

API response bytes are saved before extraction.  Extracted rows represent raw
occurrences, not deduplicated works; DOI normalization and deduplication belong
to Member 4.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd

from src.api import ApiPage
from src.files import (
    MANIFEST_COLUMNS,
    build_manifest_record,
    canonical_project_path,
    register_manifest_record,
    save_raw_snapshot_bytes,
    sha256_file,
)
from src.raw_ref import canonical_raw_ref as canonical_occurrence_ref
from src.raw_ref import strict_json_loads


EXTRACT_COLUMNS = (
    "source",
    "source_id",
    "doi",
    "title",
    "raw_date",
    "work_type",
    "authorships",
    "institutions",
    "countries",
    "abstract_inverted_index",
    "citation_count",
    "topics",
    "publisher",
    "raw_ref",
)

INVENTORY_COMBINATIONS = {
    ("openalex", "ror_lookup", False, "openalex_list"),
    ("openalex", "openalex_works", True, "openalex_list"),
    ("crossref", "crossref_independent", True, "crossref_list"),
    ("crossref", "crossref_doi_lookup", True, "crossref_lookup"),
}
EXTRACTABLE_STREAMS = {
    "openalex": {"openalex_works"},
    "crossref": {"crossref_independent", "crossref_doi_lookup"},
}


@dataclass(frozen=True)
class SnapshotEvidence:
    path: Path
    file: str
    sha256: str
    rows: int
    created: bool
    retrieved_at_utc: str
    source_url: str
    manifest_registered: bool


def _json_cell(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _scalar_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                return item.strip()
    return None


def _nullable_integer(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Expected an integer or null, got {value!r}")
    return value


def _raw_ref(file: str, locator: str, source_id: str | None) -> str:
    """Create the shared canonical identity with optional source metadata."""

    base = json.loads(canonical_occurrence_ref(file, locator))
    if source_id is not None and str(source_id).strip():
        base["source_id"] = str(source_id)
    return _json_cell(base)  # type: ignore[return-value]


def _openalex_institutions(authorships: Any) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    if not isinstance(authorships, list):
        return output
    for author_index, authorship in enumerate(authorships):
        if not isinstance(authorship, dict):
            continue
        author = authorship.get("author") if isinstance(authorship.get("author"), dict) else {}
        institutions = authorship.get("institutions")
        if not isinstance(institutions, list):
            institutions = []
        for institution_index, institution in enumerate(institutions):
            if not isinstance(institution, dict):
                continue
            output.append({
                "author_id": author.get("id"),
                "author_index": author_index,
                "institution_index": institution_index,
                "institution_id": institution.get("id"),
                "ror_id": institution.get("ror"),
                "name": institution.get("display_name"),
                "country_code": institution.get("country_code"),
            })
    return output


def _crossref_institutions(authors: Any) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    if not isinstance(authors, list):
        return output
    for author_index, author in enumerate(authors):
        if not isinstance(author, dict):
            continue
        affiliations = author.get("affiliation")
        if not isinstance(affiliations, list):
            affiliations = []
        for affiliation_index, affiliation in enumerate(affiliations):
            if not isinstance(affiliation, dict):
                continue
            identifier = affiliation.get("id") or affiliation.get("ROR") or affiliation.get("ror")
            output.append({
                "author_index": author_index,
                "affiliation_index": affiliation_index,
                "institution_id": identifier,
                "ror_id": affiliation.get("ROR") or affiliation.get("ror"),
                "name": affiliation.get("name"),
                "country_code": affiliation.get("country_code"),
            })
    return output


def _openalex_publisher(record: Mapping[str, Any]) -> str | None:
    location = record.get("primary_location")
    if not isinstance(location, dict):
        return None
    source = location.get("source")
    if not isinstance(source, dict):
        return None
    return _scalar_text(source.get("host_organization_name"))


def extract_openalex_items(
    items: Sequence[Mapping[str, Any]],
    *,
    raw_file: str,
    record_indexes: Sequence[int] | None = None,
) -> pd.DataFrame:
    """Extract OpenAlex occurrences from one saved list page."""

    rows: list[dict[str, Any]] = []
    indexes = list(range(len(items))) if record_indexes is None else list(record_indexes)
    if len(indexes) != len(items) or any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in indexes):
        raise ValueError("record_indexes must contain one nonnegative integer per item")
    for index, record in zip(indexes, items):
        source_id = _scalar_text(record.get("id"))
        authorships = record.get("authorships")
        institutions = _openalex_institutions(authorships)
        countries = record.get("countries_distinct")
        if countries is None:
            countries = sorted({
                item["country_code"]
                for item in institutions
                if isinstance(item.get("country_code"), str) and item["country_code"]
            })
        raw_date = {
            key: record.get(key)
            for key in ("publication_date", "publication_year")
            if record.get(key) is not None
        }
        rows.append({
            "source": "openalex",
            "source_id": source_id,
            "doi": _scalar_text(record.get("doi")),
            "title": _scalar_text(record.get("title")) or _scalar_text(record.get("display_name")),
            "raw_date": _json_cell(raw_date) if raw_date else None,
            "work_type": _scalar_text(record.get("type")),
            "authorships": _json_cell(authorships) if authorships is not None else None,
            "institutions": _json_cell(institutions),
            "countries": _json_cell(countries) if countries is not None else None,
            "abstract_inverted_index": _json_cell(record.get("abstract_inverted_index"))
            if record.get("abstract_inverted_index") is not None else None,
            "citation_count": _nullable_integer(record.get("cited_by_count")),
            "topics": _json_cell(record.get("topics")) if record.get("topics") is not None else None,
            "publisher": _openalex_publisher(record),
            "raw_ref": _raw_ref(raw_file, f"/results/{index}", source_id),
        })
    return _typed_extract_frame(rows)


def extract_crossref_items(
    items: Sequence[Mapping[str, Any]],
    *,
    raw_file: str,
    lookup: bool = False,
    record_indexes: Sequence[int] | None = None,
) -> pd.DataFrame:
    """Extract Crossref list occurrences or one singleton lookup."""

    rows: list[dict[str, Any]] = []
    indexes = list(range(len(items))) if record_indexes is None else list(record_indexes)
    if len(indexes) != len(items) or any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in indexes):
        raise ValueError("record_indexes must contain one nonnegative integer per item")
    for index, record in zip(indexes, items):
        source_id = _scalar_text(record.get("DOI")) or _scalar_text(record.get("URL"))
        authors = record.get("author")
        raw_date = {
            key: record.get(key)
            for key in ("published", "published-print", "published-online", "issued")
            if record.get(key) is not None
        }
        locator = "/message" if lookup else f"/message/items/{index}"
        rows.append({
            "source": "crossref",
            "source_id": source_id,
            "doi": _scalar_text(record.get("DOI")),
            "title": _scalar_text(record.get("title")),
            "raw_date": _json_cell(raw_date) if raw_date else None,
            "work_type": _scalar_text(record.get("type")),
            "authorships": _json_cell(authors) if authors is not None else None,
            "institutions": _json_cell(_crossref_institutions(authors)),
            "countries": None,
            "abstract_inverted_index": None,
            "citation_count": _nullable_integer(record.get("is-referenced-by-count")),
            "topics": _json_cell(record.get("subject")) if record.get("subject") is not None else None,
            "publisher": _scalar_text(record.get("publisher")),
            "raw_ref": _raw_ref(raw_file, locator, source_id),
        })
    return _typed_extract_frame(rows)


def _typed_extract_frame(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=EXTRACT_COLUMNS)
    for column in ("source", "source_id", "doi", "title", "raw_date", "work_type",
                   "authorships", "institutions", "countries", "abstract_inverted_index",
                   "topics", "publisher", "raw_ref"):
        frame[column] = frame[column].astype("string")
    frame["citation_count"] = pd.array(frame["citation_count"], dtype="Int64")
    return frame


def _read_json_bytes(path: Path) -> Any:
    try:
        return strict_json_loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"Invalid saved JSON page: {path}") from None


def extract_snapshot_file(
    path: str | Path,
    *,
    source: str,
    project_root: str | Path,
    selected_indexes: Sequence[int] | None = None,
) -> pd.DataFrame:
    """Re-extract a saved OpenAlex/Crossref response without network access."""

    file_path = Path(path)
    root = Path(project_root).resolve()
    relative = canonical_project_path(file_path, root)
    payload = _read_json_bytes(file_path)
    if not isinstance(payload, dict):
        raise ValueError("API snapshot root must be a JSON object")

    if source == "openalex":
        items = payload.get("results")
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError("OpenAlex snapshot requires results[]")
        indexes = list(range(len(items))) if selected_indexes is None else list(selected_indexes)
        if any(index >= len(items) for index in indexes):
            raise ValueError("OpenAlex selection index is outside the saved page")
        return extract_openalex_items([items[index] for index in indexes], raw_file=relative, record_indexes=indexes)
    if source == "crossref":
        message = payload.get("message")
        if not isinstance(message, dict):
            raise ValueError("Crossref snapshot requires message object")
        if "items" in message:
            if not isinstance(message.get("items"), list):
                raise ValueError("Crossref list snapshot requires message.items[]")
            items = message["items"]
            if not all(isinstance(item, dict) for item in items):
                raise ValueError("Crossref message.items must contain objects")
            indexes = list(range(len(items))) if selected_indexes is None else list(selected_indexes)
            if any(index >= len(items) for index in indexes):
                raise ValueError("Crossref selection index is outside the saved page")
            return extract_crossref_items(
                [items[index] for index in indexes], raw_file=relative, record_indexes=indexes
            )
        if selected_indexes not in (None, [], (), [0], (0,)):
            raise ValueError("Crossref lookup selection must be empty or index 0")
        if selected_indexes in ([], ()):
            return _typed_extract_frame([])
        return extract_crossref_items([message], raw_file=relative, lookup=True, record_indexes=[0])
    raise ValueError("source must be openalex or crossref")


def extract_snapshot_files(
    paths: Iterable[str | Path],
    *,
    source: str,
    project_root: str | Path,
    selections: Mapping[str, Sequence[int]] | None = None,
) -> pd.DataFrame:
    root = Path(project_root).resolve()
    frames = []
    for path in paths:
        relative = canonical_project_path(path, root)
        selected = None if selections is None else selections.get(relative, ())
        frames.append(extract_snapshot_file(
            path, source=source, project_root=root, selected_indexes=selected
        ))
    if not frames:
        return _typed_extract_frame([])
    return _typed_extract_frame(pd.concat(frames, ignore_index=True).to_dict("records"))


def _existing_manifest_row(manifest_path: Path, file_name: str) -> dict[str, str] | None:
    if not manifest_path.is_file():
        return None
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            if row.get("file") == file_name:
                return dict(row)
    return None


def _preflight_snapshot_paths(
    destination: str | Path,
    *,
    project_root: str | Path,
    manifest_path: str | Path | None,
    allowed_raw_root: str | Path | None,
) -> tuple[Path, Path, Path | None, str, dict[str, str] | None]:
    """Validate all destinations and existing evidence before any write."""

    root = Path(project_root).resolve()
    target = Path(destination)
    target = (target if target.is_absolute() else root / target).resolve()
    raw_root = Path(allowed_raw_root) if allowed_raw_root is not None else root / "data" / "raw"
    raw_root = (raw_root if raw_root.is_absolute() else root / raw_root).resolve()
    try:
        raw_root.relative_to(root)
    except ValueError:
        raise ValueError("Allowed raw root must be inside the project/run root") from None
    file_name = canonical_project_path(target, root, raw_root)
    if target == raw_root or target.name in {"", ".", ".."}:
        raise ValueError("Snapshot destination must be a file below the allowed raw root")
    if target.is_symlink() or any(parent.is_symlink() for parent in target.parents if parent != root.parent):
        raise ValueError("Snapshot destination cannot traverse a symlink")
    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)

    manifest: Path | None = None
    previous: dict[str, str] | None = None
    if manifest_path is not None:
        manifest = Path(manifest_path)
        manifest = (manifest if manifest.is_absolute() else root / manifest).resolve()
        canonical_project_path(manifest, root, raw_root)
        if manifest == target or manifest.is_symlink() or not manifest.parent.is_dir():
            raise ValueError("Manifest destination is invalid or conflicts with the snapshot")
        if manifest.exists() and not manifest.is_file():
            raise ValueError("Manifest destination must be a regular file or absent")
        if manifest.is_file():
            with manifest.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if reader.fieldnames != list(MANIFEST_COLUMNS):
                    raise ValueError("Existing MANIFEST header is invalid")
                seen: set[str] = set()
                for row in reader:
                    if None in row or set(row) != set(MANIFEST_COLUMNS) or any(value is None for value in row.values()):
                        raise ValueError("Existing MANIFEST row is malformed")
                    existing_file = canonical_project_path(row["file"], root, raw_root)
                    if existing_file != row["file"] or existing_file in seen:
                        raise ValueError("Existing MANIFEST path is noncanonical or duplicated")
                    seen.add(existing_file)
                    raw_path = root / existing_file
                    if raw_path.is_symlink() or not raw_path.is_file() or sha256_file(raw_path) != row["sha256"].lower():
                        raise ValueError("Existing MANIFEST raw file/hash integrity mismatch")
                    if existing_file == file_name:
                        previous = dict(row)
    return root, target, manifest, file_name, previous


def save_page_snapshot(
    page: ApiPage,
    destination: str | Path,
    *,
    project_root: str | Path,
    manifest_path: str | Path | None = None,
    allowed_raw_root: str | Path | None = None,
    notes: str = "",
) -> SnapshotEvidence:
    """Save exact page bytes and optionally register a pilot/official manifest."""

    root, target, manifest, file_name, previous = _preflight_snapshot_paths(
        destination,
        project_root=project_root,
        manifest_path=manifest_path,
        allowed_raw_root=allowed_raw_root,
    )
    if target.exists() and previous is None and manifest is not None:
        raise ValueError("Cached snapshot cannot be reused without its manifest evidence")
    result = save_raw_snapshot_bytes(page.response.content, target)
    retrieved = result["retrieved_at_utc"] or page.response.metadata.retrieved_at_utc
    registered = False

    if manifest is not None:
        if previous is not None:
            retrieved = previous["retrieved_at_utc"]
        record = build_manifest_record(
            target,
            page.response.metadata.safe_url,
            previous["retrieved_at_utc"] if previous else retrieved,
            len(page.items),
            previous["notes"] if previous else notes,
            project_root=root,
        )
        registered = register_manifest_record(manifest, record, root)

    return SnapshotEvidence(
        path=target,
        file=file_name,
        sha256=sha256_file(target),
        rows=len(page.items),
        created=bool(result["created"]),
        retrieved_at_utc=retrieved,
        source_url=page.response.metadata.safe_url,
        manifest_registered=registered,
    )


def write_extract_csv(
    frame: pd.DataFrame,
    destination: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Atomically write a contract-shaped UTF-8 CSV."""

    if list(frame.columns) != list(EXTRACT_COLUMNS):
        raise ValueError("Extract frame does not match the shared 14-column schema")
    target = Path(destination)
    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)
    if target.exists() and not overwrite:
        raise FileExistsError(target)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".part", dir=target.parent)
    temp = Path(temp_name)
    os.close(fd)
    try:
        frame.to_csv(temp, index=False, encoding="utf-8", lineterminator="\n")
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def _discover_json_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted(path.rglob("*.json"))
    raise FileNotFoundError(path)


def load_selection_inventory(
    selection_path: str | Path,
    manifest_path: str | Path,
    *,
    project_root: str | Path,
    source: str,
    streams: Sequence[str] | None = None,
) -> tuple[list[Path], dict[str, list[int]]]:
    """Validate pilot inventory/manifest hashes and return exact replay inputs."""

    root = Path(project_root).resolve()
    if source not in EXTRACTABLE_STREAMS:
        raise ValueError("Replay source must be openalex or crossref")
    payload = _read_json_bytes(Path(selection_path))
    if not isinstance(payload, dict) or payload.get("version") != 2 or not isinstance(payload.get("files"), list):
        raise ValueError("Selection metadata requires version=2 and files[]")
    manifest = Path(manifest_path)
    with manifest.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(MANIFEST_COLUMNS):
            raise ValueError("Replay manifest header is invalid")
        rows = list(reader)
    manifest_rows: dict[str, dict[str, str]] = {}
    for row in rows:
        if None in row or set(row) != set(MANIFEST_COLUMNS) or row["file"] in manifest_rows:
            raise ValueError("Replay manifest contains malformed or duplicate rows")
        manifest_rows[row["file"]] = row

    requested = list(streams or ())
    if len(requested) != len(set(requested)):
        raise ValueError("Requested inventory streams must be unique")
    unknown_requested = set(requested) - EXTRACTABLE_STREAMS[source]
    if unknown_requested:
        raise ValueError(f"Requested stream is unknown or incompatible with {source}: {sorted(unknown_requested)}")
    wanted = set(requested)
    validated: list[tuple[dict[str, Any], Path, str, list[int]]] = []
    seen: set[str] = set()
    for item in payload["files"]:
        if not isinstance(item, dict):
            raise ValueError("Selection inventory entries must be objects")
        file_name = item.get("file")
        if not isinstance(file_name, str) or file_name in seen:
            raise ValueError("Selection inventory file paths must be unique strings")
        seen.add(file_name)
        canonical = canonical_project_path(file_name, root, "data/raw")
        if canonical != file_name:
            raise ValueError("Selection inventory path is not canonical")
        extract = item.get("extract")
        if type(extract) is not bool:
            raise ValueError("Selection inventory extract flag must be a JSON Boolean")
        combination = (item.get("source"), item.get("stream"), extract, item.get("envelope"))
        if combination not in INVENTORY_COMBINATIONS:
            raise ValueError("Selection inventory source/stream/extract/envelope combination is invalid")
        indexes = item.get("selected_indexes")
        pulled = item.get("pulled")
        if (
            not isinstance(indexes, list)
            or len(indexes) != len(set(indexes))
            or any(isinstance(index, bool) or not isinstance(index, int) or index < 0 for index in indexes)
            or isinstance(pulled, bool)
            or not isinstance(pulled, int)
            or pulled < 0
            or any(index >= pulled for index in indexes)
        ):
            raise ValueError("Selection indexes/pulled count are invalid")
        raw = root / file_name
        manifest_row = manifest_rows.get(file_name)
        if manifest_row is None or raw.is_symlink() or not raw.is_file():
            raise ValueError("Selection inventory file is absent from the verified manifest")
        digest = sha256_file(raw)
        if item.get("sha256") != digest or manifest_row.get("sha256", "").lower() != digest:
            raise ValueError("Selection inventory or manifest hash mismatch")
        if manifest_row.get("rows") != str(pulled):
            raise ValueError("Selection inventory pulled count contradicts manifest rows")
        raw_payload = _read_json_bytes(raw)
        if not isinstance(raw_payload, dict):
            raise ValueError("Selection inventory raw response must be a JSON object")
        envelope = item["envelope"]
        if envelope == "openalex_list":
            records = raw_payload.get("results")
            if not isinstance(records, list):
                raise ValueError("OpenAlex inventory envelope contradicts raw results[]")
        else:
            message = raw_payload.get("message")
            if not isinstance(message, dict):
                raise ValueError("Crossref inventory envelope requires message object")
            if envelope == "crossref_list":
                records = message.get("items")
                if not isinstance(records, list):
                    raise ValueError("Crossref list inventory contradicts raw message.items[]")
            else:
                if "items" in message:
                    raise ValueError("Crossref lookup inventory cannot contain message.items")
                identifier = message.get("DOI") or message.get("URL")
                if not isinstance(identifier, str) or not identifier.strip():
                    raise ValueError("Crossref lookup inventory must contain one identified work")
                records = [message]
        if not all(isinstance(record, dict) for record in records):
            raise ValueError("Selection inventory raw records must be JSON objects")
        if len(records) != pulled:
            raise ValueError("Selection inventory pulled count contradicts raw response shape")
        validated.append((item, raw, file_name, indexes))

    paths: list[Path] = []
    selections: dict[str, list[int]] = {}
    for item, raw, file_name, indexes in validated:
        if item["extract"] is not True or item["source"] != source or (wanted and item["stream"] not in wanted):
            continue
        paths.append(raw)
        selections[file_name] = indexes
    return paths, selections


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline extraction of saved Member 2 API pages")
    parser.add_argument("--source", choices=("openalex", "crossref"), required=True)
    parser.add_argument("--input", type=Path, help="Saved JSON page or directory")
    parser.add_argument("--selection-metadata", type=Path, help="Validated pilot selection inventory")
    parser.add_argument("--manifest", type=Path, help="Run-local manifest for selection replay")
    parser.add_argument("--stream", action="append", default=[], help="Inventory stream(s) to replay")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)

    if args.selection_metadata:
        if args.input is not None or args.manifest is None:
            parser.error("--selection-metadata requires --manifest and cannot be combined with --input")
        paths, selections = load_selection_inventory(
            args.selection_metadata,
            args.manifest,
            project_root=args.project_root,
            source=args.source,
            streams=args.stream,
        )
        frame = extract_snapshot_files(paths, source=args.source, project_root=args.project_root, selections=selections)
    else:
        if args.input is None:
            parser.error("either --input or --selection-metadata is required")
        frame = extract_snapshot_files(
            _discover_json_files(args.input), source=args.source, project_root=args.project_root
        )
    write_extract_csv(frame, args.output, overwrite=args.overwrite)
    print(f"Extracted {len(frame)} {args.source} occurrences to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
