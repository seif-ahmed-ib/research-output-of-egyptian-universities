"""Offline DOI integration, ROR resolution, lineage, and reporting for M2."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
from numbers import Integral
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

import pandas as pd

from src.collect import EXTRACT_COLUMNS
from src.output_guard import OutputGuardError, SyntheticPaths, write_demo_outputs
from src.raw_ref import occurrence_key, strict_json_loads


INTEGRATED_COLUMNS = (
    "work_id",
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
    "source_presence",
    "source_refs",
    "field_sources",
)

MAPPING_COLUMNS = ("source", "source_id", "work_id", "raw_ref")
UNMATCHED_COLUMNS = (
    "work_id",
    "source",
    "source_id",
    "raw_ref",
    "affiliation_locator",
    "institution_id",
    "institution_name",
    "ror_id",
    "country_code",
    "reason",
)

SCALAR_FIELDS = (
    "title",
    "raw_date",
    "work_type",
    "abstract_inverted_index",
    "topics",
    "publisher",
)

DEFAULT_FIELD_PRIORITY: dict[str, tuple[str, ...]] = {
    "title": ("openalex", "crossref"),
    "raw_date": ("openalex", "crossref"),
    "work_type": ("openalex", "crossref"),
    "abstract_inverted_index": ("openalex", "crossref"),
    "topics": ("openalex", "crossref"),
    "publisher": ("crossref", "openalex"),
}

DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
ARRAY_JSON_FIELDS = ("authorships", "institutions", "countries", "topics")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
OPENALEX_INSTITUTION_PATTERN = re.compile(r"^(?:https://openalex\.org/)?I[1-9][0-9]*$")


@dataclass(frozen=True)
class IntegrationResult:
    works: pd.DataFrame
    mapping: pd.DataFrame
    unmatched: pd.DataFrame
    stats: dict[str, Any]


def _missing(value: Any) -> bool:
    if value is None or value is pd.NA:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return bool(result) if isinstance(result, (bool, type(pd.NA))) and result is not pd.NA else False


def _string_or_none(value: Any) -> str | None:
    return None if _missing(value) else str(value).strip()


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _json_value(value: Any, label: str, *, nullable: bool = True) -> Any:
    if _missing(value):
        if nullable:
            return None
        raise ValueError(f"{label} cannot be missing")
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{label} must be JSON text")
    try:
        return strict_json_loads(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} is not strict JSON") from exc


def _raw_ref_objects(value: Any, source_id: str) -> list[dict[str, Any]]:
    parsed = _json_value(value, "raw_ref", nullable=False)
    values = parsed if isinstance(parsed, list) else [parsed]
    if not values:
        raise ValueError("raw_ref contributor array cannot be empty")
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in values:
        if not isinstance(item, dict):
            raise ValueError("raw_ref contributors must be JSON objects")
        identity = occurrence_key(item, source_id=source_id)
        if identity in seen:
            raise ValueError("Duplicate occurrence inside raw_ref contributors")
        seen.add(identity)
        output.append(dict(item))
    return output


def _canonical_doi(value: Any, label: str) -> str | None:
    if _missing(value):
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label} DOI must be a string or missing")
    doi = value.strip()
    if doi != value or doi.lower() != doi or not DOI_PATTERN.fullmatch(doi):
        raise ValueError(f"{label} DOI must be normalized canonical DOI text")
    return doi


def _validate_nested_cells(row: Any, source: str) -> None:
    for field in ARRAY_JSON_FIELDS:
        raw = getattr(row, field)
        if _missing(raw):
            continue
        value = _json_value(raw, f"{source}.{field}")
        if value is None:
            raise ValueError(f"{source}.{field} JSON null is not a missing-value encoding")
        if not isinstance(value, list):
            raise ValueError(f"{source}.{field} must be a JSON array or missing")
    if not _missing(row.abstract_inverted_index):
        abstract = _json_value(row.abstract_inverted_index, f"{source}.abstract_inverted_index")
        if abstract is None:
            raise ValueError(f"{source}.abstract_inverted_index JSON null is not a missing-value encoding")
        if not isinstance(abstract, dict):
            raise ValueError(f"{source}.abstract_inverted_index must be a JSON object or missing")
    if not _missing(row.raw_date):
        raw_date = _json_value(row.raw_date, f"{source}.raw_date")
        if raw_date is None:
            raise ValueError(f"{source}.raw_date JSON null is not a missing-value encoding")


def _validate_citation(value: Any, source: str) -> int | None:
    if _missing(value):
        return None
    if isinstance(value, bool) or not isinstance(value, Integral) or int(value) < 0:
        raise ValueError(f"{source} citation_count must be a nonnegative integer or missing")
    return int(value)


def validate_cleaned_source(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    """Validate M4's cleaned handoff without silently cleaning it again."""

    if list(frame.columns) != list(EXTRACT_COLUMNS):
        raise ValueError(f"{source} cleaned input must have the exact ordered 14-column schema")
    checked = frame.copy(deep=True)
    if checked.empty:
        checked["citation_count"] = pd.array([], dtype="Int64")
        return checked
    if any(not isinstance(value, str) or value != source for value in checked["source"]):
        raise ValueError(f"{source} cleaned input has an invalid source label")
    ids = checked["source_id"]
    if any(not isinstance(value, str) or not value.strip() or value != value.strip() for value in ids) or ids.duplicated().any():
        raise ValueError(f"{source} source_id must be nonmissing and unique")
    checked["source_id"] = pd.array(ids, dtype="string")

    dois = checked["doi"].map(lambda value: _canonical_doi(value, source))
    non_null_doi = dois[dois.notna()]
    if non_null_doi.duplicated().any():
        raise ValueError(f"{source} non-null DOI must be unique after cleaning")
    checked["doi"] = pd.array(dois, dtype="string")
    checked["citation_count"] = pd.array(
        [_validate_citation(value, source) for value in checked["citation_count"]], dtype="Int64"
    )

    occurrence_owner: dict[str, str] = {}
    for row in checked.itertuples(index=False):
        _validate_nested_cells(row, source)
        for ref in _raw_ref_objects(row.raw_ref, str(row.source_id)):
            key = occurrence_key(ref, source_id=str(row.source_id))
            previous = occurrence_owner.get(key)
            if previous is not None and previous != str(row.source_id):
                raise ValueError("One raw occurrence is assigned to conflicting source IDs")
            occurrence_owner[key] = str(row.source_id)
    return checked


def deterministic_work_id(*, doi: str | None, source: str | None, source_id: str | None) -> str:
    """Provisional, documented SHA-256 identity used until team policy is frozen."""

    if doi:
        namespace = f"doi:{doi}"
    else:
        if not source or not source_id:
            raise ValueError("Missing-DOI work IDs require source and source_id")
        namespace = f"source:{source}:{source_id}"
    return "wk_" + hashlib.sha256(namespace.encode("utf-8")).hexdigest()[:16]


def _row_dict(row: pd.Series | None) -> dict[str, Any] | None:
    return None if row is None else row.to_dict()


def _choose_field(
    field: str,
    rows: Mapping[str, dict[str, Any] | None],
    priority: Mapping[str, Sequence[str]],
) -> tuple[Any, dict[str, str] | None]:
    for source in priority.get(field, DEFAULT_FIELD_PRIORITY[field]):
        row = rows.get(source)
        if row is not None and not _missing(row.get(field)):
            return row[field], {"source": source, "source_id": str(row["source_id"])}
    return None, None


def _affiliation_locator(source: str, item: Mapping[str, Any]) -> str | None:
    """Return a source-native JSON Pointer relative to one raw work record."""

    explicit = _string_or_none(item.get("affiliation_locator"))
    if source == "openalex":
        locator = explicit
        if locator is None:
            author_index = item.get("author_index")
            institution_index = item.get("institution_index")
            if isinstance(author_index, int) and not isinstance(author_index, bool) and isinstance(institution_index, int) and not isinstance(institution_index, bool):
                locator = f"/authorships/{author_index}/institutions/{institution_index}"
        return locator if locator and re.fullmatch(r"/authorships/[0-9]+/institutions/[0-9]+", locator) else None
    if source == "crossref":
        locator = explicit
        if locator is None:
            author_index = item.get("author_index")
            affiliation_index = item.get("affiliation_index")
            if isinstance(author_index, int) and not isinstance(author_index, bool) and isinstance(affiliation_index, int) and not isinstance(affiliation_index, bool):
                locator = f"/author/{author_index}/affiliation/{affiliation_index}"
        return locator if locator and re.fullmatch(r"/author/[0-9]+/affiliation/[0-9]+", locator) else None
    return None


def _tagged_json_items(row: dict[str, Any] | None, field: str) -> list[Any]:
    if row is None or _missing(row.get(field)):
        return []
    value = _json_value(row[field], field)
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a JSON array")
    values = value
    refs = _raw_ref_objects(row["raw_ref"], str(row["source_id"]))
    contributor_ref = refs[0]
    output: list[Any] = []
    for position, item in enumerate(values):
        if isinstance(item, dict):
            tagged = dict(item)
            tagged.setdefault("source", str(row["source"]))
            tagged.setdefault("source_id", str(row["source_id"]))
            tagged.setdefault("contributor_raw_ref", contributor_ref)
            if field == "institutions":
                locator = _affiliation_locator(str(row["source"]), tagged)
                if locator is not None:
                    tagged["affiliation_locator"] = locator
            output.append(tagged)
        else:
            output.append({"source": str(row["source"]), "source_id": str(row["source_id"]), "value": item})
    return output


def _countries(rows: Mapping[str, dict[str, Any] | None]) -> list[str]:
    result: set[str] = set()
    for row in rows.values():
        if row is None or _missing(row.get("countries")):
            continue
        value = _json_value(row["countries"], "countries")
        if isinstance(value, list):
            result.update(str(code).upper() for code in value if isinstance(code, str) and code.strip())
    return sorted(result)


def _source_refs(rows: Mapping[str, dict[str, Any] | None]) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in rows.values():
        if row is None:
            continue
        for ref in _raw_ref_objects(row["raw_ref"], str(row["source_id"])):
            key = occurrence_key(ref, source_id=str(row["source_id"]))
            if key not in seen:
                refs.append(ref)
                seen.add(key)
    return refs


def _combine_work(
    openalex_row: dict[str, Any] | None,
    crossref_row: dict[str, Any] | None,
    *,
    priority: Mapping[str, Sequence[str]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows = {"openalex": openalex_row, "crossref": crossref_row}
    present = [source for source, row in rows.items() if row is not None]
    if not present:
        raise ValueError("Cannot combine an empty work")
    doi = next((_string_or_none(row["doi"]) for row in rows.values() if row is not None and not _missing(row["doi"])), None)
    fallback_source = present[0]
    fallback_row = rows[fallback_source]
    work_id = deterministic_work_id(
        doi=doi,
        source=fallback_source,
        source_id=str(fallback_row["source_id"]) if fallback_row else None,
    )
    field_sources: dict[str, Any] = {}
    output: dict[str, Any] = {"work_id": work_id, "doi": doi}
    for field in SCALAR_FIELDS:
        value, evidence = _choose_field(field, rows, priority)
        output[field] = value
        if evidence is not None:
            field_sources[field] = evidence

    authorships = _tagged_json_items(openalex_row, "authorships") + _tagged_json_items(crossref_row, "authorships")
    institutions = _tagged_json_items(openalex_row, "institutions") + _tagged_json_items(crossref_row, "institutions")
    output["authorships"] = _json_dump(authorships)
    output["institutions"] = _json_dump(institutions)
    output["countries"] = _json_dump(_countries(rows))

    # The unified metric is explicitly OpenAlex-only; Crossref evidence remains
    # in the source extract and field provenance, never added or maximized.
    citation = None if openalex_row is None else openalex_row.get("citation_count")
    output["citation_count"] = None if _missing(citation) else int(citation)
    if output["citation_count"] is not None:
        field_sources["citation_count"] = {
            "source": "openalex",
            "source_id": str(openalex_row["source_id"]),
        }

    output["source_presence"] = "both" if len(present) == 2 else f"{present[0]}_only"
    output["source_refs"] = _json_dump(_source_refs(rows))
    output["field_sources"] = _json_dump(field_sources)

    mappings: list[dict[str, Any]] = []
    for source in present:
        row = rows[source]
        refs = _raw_ref_objects(row["raw_ref"], str(row["source_id"]))
        mappings.append({
            "source": source,
            "source_id": str(row["source_id"]),
            "work_id": work_id,
            "raw_ref": _json_dump(refs),
        })
    return output, mappings


def integrate_works(
    openalex: pd.DataFrame,
    crossref: pd.DataFrame,
    *,
    field_priority: Mapping[str, Sequence[str]] | None = None,
    duplicate_lineage: pd.DataFrame | None = None,
    duplicate_payloads: pd.DataFrame | None = None,
) -> IntegrationResult:
    """Outer-merge cleaned source works by non-null DOI only."""

    oa = validate_cleaned_source(openalex, "openalex")
    cr = validate_cleaned_source(crossref, "crossref")
    physical_owners: dict[str, tuple[str, str]] = {}
    for frame in (oa, cr):
        for row in frame.itertuples(index=False):
            for ref in _raw_ref_objects(row.raw_ref, str(row.source_id)):
                identity = occurrence_key(ref, source_id=str(row.source_id))
                owner = (str(row.source), str(row.source_id))
                if identity in physical_owners and physical_owners[identity] != owner:
                    raise ValueError("One physical raw occurrence is assigned across sources or source IDs")
                physical_owners[identity] = owner
    priority = {**DEFAULT_FIELD_PRIORITY, **dict(field_priority or {})}
    for field, order in priority.items():
        if field not in SCALAR_FIELDS or not order or set(order) - {"openalex", "crossref"}:
            raise ValueError(f"Invalid field priority for {field}")

    oa_non = oa[oa["doi"].notna()].copy()
    cr_non = cr[cr["doi"].notna()].copy()
    joined = pd.merge(
        oa_non.reset_index(names="_oa_index")[["_oa_index", "doi"]],
        cr_non.reset_index(names="_cr_index")[["_cr_index", "doi"]],
        on="doi",
        how="outer",
        indicator=True,
        validate="one_to_one",
    )

    work_rows: list[dict[str, Any]] = []
    mapping_rows: list[dict[str, Any]] = []
    merge_counts = {"both": 0, "openalex_only": 0, "crossref_only": 0}
    for _, merged in joined.iterrows():
        oa_row = None if pd.isna(merged["_oa_index"]) else _row_dict(oa.loc[int(merged["_oa_index"])])
        cr_row = None if pd.isna(merged["_cr_index"]) else _row_dict(cr.loc[int(merged["_cr_index"])])
        work, mappings = _combine_work(oa_row, cr_row, priority=priority)
        work_rows.append(work)
        mapping_rows.extend(mappings)
        merge_counts[work["source_presence"]] += 1

    for _, row in oa[oa["doi"].isna()].iterrows():
        work, mappings = _combine_work(_row_dict(row), None, priority=priority)
        work_rows.append(work)
        mapping_rows.extend(mappings)
        merge_counts["openalex_only"] += 1
    for _, row in cr[cr["doi"].isna()].iterrows():
        work, mappings = _combine_work(None, _row_dict(row), priority=priority)
        work_rows.append(work)
        mapping_rows.extend(mappings)
        merge_counts["crossref_only"] += 1

    works = pd.DataFrame(work_rows, columns=INTEGRATED_COLUMNS)
    mapping = pd.DataFrame(mapping_rows, columns=MAPPING_COLUMNS)
    if works["work_id"].duplicated().any():
        raise ValueError("Deterministic work_id collision detected")
    if works["doi"].dropna().duplicated().any():
        raise ValueError("Integrated non-null DOI must be unique")
    if mapping.duplicated(["source", "source_id"]).any():
        raise ValueError("source_work_mapping primary key is not unique")
    if not set(mapping["work_id"]).issubset(set(works["work_id"])):
        raise ValueError("source_work_mapping contains an invalid work foreign key")

    for column in INTEGRATED_COLUMNS:
        if column != "citation_count":
            works[column] = works[column].astype("string")
    works["citation_count"] = pd.array(works["citation_count"], dtype="Int64")
    mapping = mapping.astype("string")
    stats = {
        "openalex_cleaned_rows": len(oa),
        "crossref_cleaned_rows": len(cr),
        "openalex_non_null_doi": int(oa["doi"].notna().sum()),
        "crossref_non_null_doi": int(cr["doi"].notna().sum()),
        "integrated_works": len(works),
        "mapping_rows": len(mapping),
        **merge_counts,
        "id_policy": "sha256-16-v1-provisional",
        "field_priority": {key: list(value) for key, value in priority.items()},
    }
    result = IntegrationResult(
        works=works,
        mapping=mapping,
        unmatched=pd.DataFrame(columns=UNMATCHED_COLUMNS),
        stats=stats,
    )
    if duplicate_lineage is not None:
        result = apply_duplicate_lineage(result, duplicate_lineage, duplicate_payloads=duplicate_payloads)
    return result


def apply_duplicate_lineage(
    result: IntegrationResult,
    lineage: pd.DataFrame,
    *,
    duplicate_payloads: pd.DataFrame | None = None,
) -> IntegrationResult:
    """Resolve duplicate edges by physical occurrence, then aggregate logical IDs."""

    required = {"source", "source_id", "raw_ref", "survivor_source_id"}
    if not required <= set(lineage.columns):
        raise ValueError(f"duplicate lineage missing columns: {sorted(required - set(lineage.columns))}")
    works = result.works.copy(deep=True)
    mapping = result.mapping.copy(deep=True)
    mapping_index = {(str(row.source), str(row.source_id)): index for index, row in mapping.iterrows()}
    work_index = {str(work_id): index for index, work_id in works["work_id"].items()}

    node_meta: dict[str, tuple[str, str, dict[str, Any]]] = {}
    terminal_work: dict[str, str] = {}
    logical_nodes: dict[tuple[str, str], list[str]] = {}
    for mapped in mapping.itertuples(index=False):
        logical = (str(mapped.source), str(mapped.source_id))
        for ref in _raw_ref_objects(mapped.raw_ref, logical[1]):
            identity = occurrence_key(ref, source_id=logical[1])
            previous = node_meta.get(identity)
            if previous is not None and previous[:2] != logical:
                raise ValueError("One physical occurrence is assigned to multiple logical keys")
            node_meta[identity] = (*logical, ref)
            terminal_work[identity] = str(mapped.work_id)
            logical_nodes.setdefault(logical, []).append(identity)

    edge_rows: list[tuple[Any, str, str, str, str, dict[str, Any], Any]] = []
    ignored_rejects = 0
    for row in lineage.itertuples(index=False):
        source = _string_or_none(getattr(row, "source", None))
        source_id = _string_or_none(getattr(row, "source_id", None))
        survivor_id = _string_or_none(getattr(row, "survivor_source_id", None))
        if not survivor_id:
            ignored_rejects += 1
            continue
        if source not in {"openalex", "crossref"} or not source_id:
            raise ValueError("Contributing duplicate lineage requires valid source and source_id")
        refs = _raw_ref_objects(getattr(row, "raw_ref"), source_id)
        if len(refs) != 1:
            raise ValueError("Each duplicate edge must identify exactly one physical contributor occurrence")
        ref = refs[0]
        identity = occurrence_key(ref, source_id=source_id)
        previous = node_meta.get(identity)
        if previous is not None and previous[:2] != (source, source_id):
            raise ValueError("One physical occurrence appears under multiple source IDs")
        node_meta[identity] = (source, source_id, ref)
        logical_nodes.setdefault((source, source_id), []).append(identity)
        edge_rows.append((row, source, source_id, survivor_id, identity, ref, getattr(row, "survivor_raw_ref", None)))

    edges: dict[str, str] = {}
    rows_by_occurrence: dict[str, list[Any]] = {}
    for row, source, source_id, survivor_id, identity, ref, survivor_value in edge_rows:
        survivor_logical = (source, survivor_id)
        if _missing(survivor_value):
            candidates = list(dict.fromkeys(logical_nodes.get(survivor_logical, [])))
            if len(candidates) != 1:
                raise ValueError("Physical survivor_raw_ref is required when the logical survivor is ambiguous")
            survivor_identity = candidates[0]
        else:
            survivor_refs = _raw_ref_objects(survivor_value, survivor_id)
            if len(survivor_refs) != 1:
                raise ValueError("Each duplicate edge must identify exactly one physical survivor occurrence")
            survivor_ref = survivor_refs[0]
            survivor_identity = occurrence_key(survivor_ref, source_id=survivor_id)
            existing = node_meta.get(survivor_identity)
            if existing is None:
                raise ValueError("survivor_raw_ref does not identify a declared or cleaned occurrence")
            if existing[:2] != survivor_logical:
                raise ValueError("survivor_raw_ref contradicts survivor source metadata")
        previous_edge = edges.get(identity)
        if previous_edge is not None and previous_edge != survivor_identity:
            raise ValueError("Contradictory duplicate survivor edges for one physical occurrence")
        edges[identity] = survivor_identity
        rows_by_occurrence.setdefault(identity, []).append(row)

    resolved_work: dict[str, str] = {}

    def resolve_occurrence(identity: str, trail: tuple[str, ...] = ()) -> str:
        if identity in resolved_work:
            return resolved_work[identity]
        if identity in trail:
            raise ValueError("Cycle detected in duplicate lineage graph")
        if identity in terminal_work:
            resolved_work[identity] = terminal_work[identity]
            return terminal_work[identity]
        survivor = edges.get(identity)
        if survivor is None:
            raise ValueError("Dangling duplicate occurrence has no cleaned terminal survivor")
        if survivor == identity:
            raise ValueError("Self-loop duplicate occurrence is not a cleaned terminal")
        work_id = resolve_occurrence(survivor, (*trail, identity))
        resolved_work[identity] = work_id
        return work_id

    for identity in sorted(edges):
        resolve_occurrence(identity)

    payload_rows: dict[str, list[Any]] = {key: list(value) for key, value in rows_by_occurrence.items()}
    if duplicate_payloads is not None:
        payload_required = {"source", "source_id", "raw_ref"}
        if not payload_required <= set(duplicate_payloads.columns):
            raise ValueError("duplicate payload handoff requires source, source_id and raw_ref")
        for row in duplicate_payloads.itertuples(index=False):
            source = _string_or_none(getattr(row, "source", None))
            source_id = _string_or_none(getattr(row, "source_id", None))
            if source not in {"openalex", "crossref"} or not source_id:
                raise ValueError("Duplicate payload row has invalid source metadata")
            refs = _raw_ref_objects(getattr(row, "raw_ref"), source_id)
            if len(refs) != 1:
                raise ValueError("Duplicate payload row must identify one physical occurrence")
            identity = occurrence_key(refs[0], source_id=source_id)
            if identity not in node_meta or node_meta[identity][:2] != (source, source_id):
                raise ValueError("Duplicate payload refers to an unknown or contradictory occurrence")
            payload_rows.setdefault(identity, []).append(row)

    added_mappings = 0
    added_occurrences = 0
    logical_work: dict[tuple[str, str], str] = {
        key: str(mapping.at[index, "work_id"]) for key, index in mapping_index.items()
    }
    for identity in sorted(edges):
        source, source_id, ref = node_meta[identity]
        logical = (source, source_id)
        work_id = resolved_work[identity]
        previous_work = logical_work.get(logical)
        if previous_work is not None and previous_work != work_id:
            raise ValueError("One logical source ID resolves to multiple works")
        logical_work[logical] = work_id
        if logical not in mapping_index:
            target_index = len(mapping)
            mapping.loc[target_index] = {"source": source, "source_id": source_id, "work_id": work_id, "raw_ref": "[]"}
            mapping_index[logical] = target_index
            added_mappings += 1
        target_index = mapping_index[logical]
        existing = _json_value(mapping.at[target_index, "raw_ref"], "mapping.raw_ref", nullable=False)
        refs = existing if isinstance(existing, list) else [existing]
        identities = {occurrence_key(item, source_id=source_id) for item in refs}
        if identity not in identities:
            refs.append(ref)
            added_occurrences += 1
        mapping.at[target_index, "raw_ref"] = _json_dump(refs)
        target_work_index = work_index[work_id]
        source_refs = _json_value(works.at[target_work_index, "source_refs"], "source_refs", nullable=False)
        source_ref_ids = {occurrence_key(item, source_id=_string_or_none(item.get("source_id"))) for item in source_refs}
        if identity not in source_ref_ids:
            source_refs.append(ref)
            works.at[target_work_index, "source_refs"] = _json_dump(source_refs)

    affiliation_evidence: dict[tuple[str, str, str], str] = {}
    payload_seen: set[tuple[str, str, str]] = set()
    for identity in sorted(edges):
        source, source_id, ref = node_meta[identity]
        work_id = resolved_work[identity]
        target_work_index = work_index[work_id]
        rows = payload_rows.get(identity, [])
        institution_payloads: list[list[Any]] = []
        authorship_payloads: list[list[Any]] = []
        for row in rows:
            record_payload = getattr(row, "record_payload", None)
            decoded_payload = None
            if not _missing(record_payload):
                decoded_payload = _json_value(record_payload, "duplicate record_payload", nullable=False)
                if not isinstance(decoded_payload, dict):
                    raise ValueError("duplicate record_payload must be a JSON object")
            for field, bucket in (("institutions", institution_payloads), ("authorships", authorship_payloads)):
                value = getattr(row, field, None)
                if _missing(value) and isinstance(decoded_payload, dict):
                    value = decoded_payload.get(field)
                if _missing(value):
                    continue
                parsed = _json_value(value, f"duplicate {field}", nullable=False)
                if not isinstance(parsed, list):
                    raise ValueError(f"duplicate {field} payload must be a JSON array")
                bucket.append(parsed)
        if not institution_payloads:
            raise ValueError("Contributing duplicate occurrence has no recoverable institutions payload")

        current_institutions = _json_value(works.at[target_work_index, "institutions"], "institutions", nullable=False)
        for payload in institution_payloads:
            for item in payload:
                if not isinstance(item, dict):
                    raise ValueError("Duplicate institution payload items must be JSON objects")
                tagged = dict(item)
                locator = _affiliation_locator(source, tagged)
                if locator is None:
                    raise ValueError("Duplicate affiliation lacks a valid original source coordinate")
                original = {key: value for key, value in tagged.items() if key not in {"source", "source_id", "contributor_raw_ref", "affiliation_locator"}}
                evidence_key = (source, identity, locator)
                canonical = _json_dump(original)
                previous = affiliation_evidence.get(evidence_key)
                if previous is not None and previous != canonical:
                    raise ValueError("Conflicting affiliation payload for one physical occurrence coordinate")
                if previous is not None:
                    continue
                affiliation_evidence[evidence_key] = canonical
                tagged["source"] = source
                tagged["source_id"] = source_id
                tagged["contributor_raw_ref"] = ref
                tagged["affiliation_locator"] = locator
                current_institutions.append(tagged)
        works.at[target_work_index, "institutions"] = _json_dump(current_institutions)

        current_authorships = _json_value(works.at[target_work_index, "authorships"], "authorships", nullable=False)
        for payload in authorship_payloads:
            for position, item in enumerate(payload):
                tagged = dict(item) if isinstance(item, dict) else {"value": item}
                key = (identity, str(position), _json_dump(tagged))
                if key in payload_seen:
                    continue
                payload_seen.add(key)
                tagged["source"] = source
                tagged["source_id"] = source_id
                tagged["contributor_raw_ref"] = ref
                current_authorships.append(tagged)
        works.at[target_work_index, "authorships"] = _json_dump(current_authorships)

    if mapping.duplicated(["source", "source_id"]).any():
        raise ValueError("Duplicate lineage broke mapping primary-key uniqueness")
    occurrence_work: dict[str, str] = {}
    for mapped in mapping.itertuples(index=False):
        for ref in _raw_ref_objects(mapped.raw_ref, str(mapped.source_id)):
            identity = occurrence_key(ref, source_id=str(mapped.source_id))
            previous = occurrence_work.get(identity)
            if previous is not None and previous != str(mapped.work_id):
                raise ValueError("One duplicate occurrence maps to conflicting works")
            occurrence_work[identity] = str(mapped.work_id)
    stats = {
        **result.stats,
        "mapping_rows": len(mapping),
        "duplicate_lineage_mappings_added": added_mappings,
        "duplicate_lineage_occurrences_added": added_occurrences,
        "duplicate_lineage_true_rejects_ignored": ignored_rejects,
    }
    return IntegrationResult(works=works, mapping=mapping.astype("string"), unmatched=result.unmatched.copy(), stats=stats)


def resolve_institutions(
    result: IntegrationResult,
    cleaned_universities: pd.DataFrame,
    *,
    openalex_institution_to_ror: Mapping[str, str] | None = None,
) -> IntegrationResult:
    """Resolve affiliation IDs to approved universities without name matching."""

    required = {"university_id", "ror_id"}
    if not required <= set(cleaned_universities.columns):
        raise ValueError("cleaned_universities requires university_id and ror_id")
    universities = cleaned_universities.loc[:, ["university_id", "ror_id"]].copy()
    if universities.isna().any().any() or universities["university_id"].duplicated().any() or universities["ror_id"].duplicated().any():
        raise ValueError("University lookup keys must be nonmissing and unique")
    ror_to_university = dict(zip(universities["ror_id"].astype(str), universities["university_id"].astype(str)))
    oa_map: dict[str, str] = {}
    for key, value in dict(openalex_institution_to_ror or {}).items():
        if not isinstance(key, str) or not key.strip() or not isinstance(value, str) or not value.strip():
            raise ValueError("OpenAlex/ROR crosswalk keys and values must be nonblank strings")
        oa_map[key.strip()] = value.strip()

    ref_lookup: dict[tuple[str, str], str] = {}
    for row in result.mapping.itertuples(index=False):
        refs = _json_value(row.raw_ref, "mapping.raw_ref", nullable=False)
        first = refs[0] if isinstance(refs, list) and refs else refs
        ref_lookup[(str(row.source), str(row.source_id))] = _json_dump(first)

    works = result.works.copy(deep=True)
    unmatched_rows: list[dict[str, Any]] = []
    unmatched_identity: dict[tuple[str, str, str, str], str] = {}
    known_foreign = 0
    resolved = 0
    for row_index, row in works.iterrows():
        institutions = _json_value(row["institutions"], "integrated institutions", nullable=False)
        if not isinstance(institutions, list):
            raise ValueError("integrated institutions must be a JSON array")
        updated: list[Any] = []
        for position, institution in enumerate(institutions):
            if not isinstance(institution, dict):
                updated.append(institution)
                continue
            item = dict(institution)
            source = _string_or_none(item.get("source")) or "unknown"
            source_id = _string_or_none(item.get("source_id")) or ""
            institution_id = _string_or_none(item.get("institution_id") or item.get("id"))
            direct_ror = _string_or_none(item.get("ror_id") or item.get("ror"))
            mapped_ror = (
                oa_map.get(institution_id)
                if source == "openalex"
                and institution_id is not None
                and OPENALEX_INSTITUTION_PATTERN.fullmatch(institution_id)
                else None
            )
            conflict = direct_ror is not None and mapped_ror is not None and direct_ror != mapped_ror
            ror_id = None if conflict else (direct_ror or mapped_ror)
            if mapped_ror is not None:
                item["crosswalk_ror_id"] = mapped_ror
            if ror_id is not None:
                item["ror_id"] = ror_id
            country = _string_or_none(item.get("country_code"))
            country = country.upper() if country else None
            university_id = ror_to_university.get(ror_id) if ror_id else None
            if conflict:
                reason = "conflicting_ror_evidence"
            elif university_id:
                item["university_id"] = university_id
                resolved += 1
                reason = None
            elif country and country != "EG":
                known_foreign += 1
                reason = None
            else:
                if ror_id:
                    reason = "unmapped_id" if country == "EG" else "unknown_country"
                else:
                    reason = "missing_id" if country == "EG" else "unknown_country"
            if reason is not None:
                contributor_ref = item.get("contributor_raw_ref")
                locator = _string_or_none(item.get("affiliation_locator"))
                if not isinstance(contributor_ref, dict) or not locator:
                    raise ValueError("Affiliation evidence lacks original contributor raw_ref/locator provenance")
                occurrence_key(contributor_ref, source_id=source_id or None)
                raw_ref = _json_dump(contributor_ref)
                identity_key = (str(row["work_id"]), source, raw_ref, locator)
                evidence = _json_dump(item)
                previous = unmatched_identity.get(identity_key)
                if previous is not None:
                    if previous != evidence:
                        raise ValueError("Conflicting affiliation evidence for one original coordinate")
                    updated.append(item)
                    continue
                unmatched_identity[identity_key] = evidence
                unmatched_rows.append({
                    "work_id": str(row["work_id"]),
                    "source": source,
                    "source_id": source_id or None,
                    "raw_ref": raw_ref,
                    "affiliation_locator": locator,
                    "institution_id": institution_id,
                    "institution_name": _string_or_none(item.get("name") or item.get("display_name")),
                    "ror_id": ror_id,
                    "country_code": country,
                    "reason": reason,
                })
            updated.append(item)
        works.at[row_index, "institutions"] = _json_dump(updated)

    unmatched = pd.DataFrame(unmatched_rows, columns=UNMATCHED_COLUMNS)
    if not unmatched.empty:
        if unmatched.duplicated(["work_id", "source", "raw_ref", "affiliation_locator"]).any():
            raise ValueError("Duplicate unmatched affiliation identity")
        unmatched = unmatched.astype("string")
    stats = {
        **result.stats,
        "resolved_egyptian_affiliations": resolved,
        "unmatched_affiliations": len(unmatched),
        "known_foreign_affiliations": known_foreign,
    }
    return IntegrationResult(works=works, mapping=result.mapping.copy(), unmatched=unmatched, stats=stats)


def build_integration_report(
    result: IntegrationResult,
    *,
    dataset_mode: str,
    limitations: Sequence[str] = (),
) -> str:
    """Generate a report from measured stats rather than handwritten counts."""

    if dataset_mode not in {"real", "synthetic", "pilot"}:
        raise ValueError("dataset_mode must be real, synthetic, or pilot")
    s = result.stats
    oa_rows = int(s["openalex_cleaned_rows"])
    cr_rows = int(s["crossref_cleaned_rows"])
    both = int(s["both"])
    oa_rate = f"{both / oa_rows:.2%}" if oa_rows else "N/A"
    cr_rate = f"{both / cr_rows:.2%}" if cr_rows else "N/A"
    expected = oa_rows + cr_rows - both
    lines = [
        "# Member 2 Integration Report",
        "",
        f"- Dataset mode: **{dataset_mode}**",
        f"- Work ID policy: `{s['id_policy']}`",
        "- Join: outer one-to-one on non-null normalized DOI; null DOI rows remain source-only.",
        "- Unified citation metric: OpenAlex only; Crossref counts are retained in source evidence.",
        "",
        "## DOI merge cardinality",
        "",
        "| Metric | Count |",
        "|---|---:|",
        f"| Cleaned OpenAlex rows | {oa_rows} |",
        f"| Cleaned Crossref rows | {cr_rows} |",
        f"| Both sources | {both} |",
        f"| OpenAlex only | {int(s['openalex_only'])} |",
        f"| Crossref only | {int(s['crossref_only'])} |",
        f"| Integrated works | {int(s['integrated_works'])} |",
        f"| Source mapping rows | {int(s['mapping_rows'])} |",
        f"| Expected works (left + right - both) | {expected} |",
        f"| Cardinality inflation | {int(s['integrated_works']) - expected} |",
        "",
        f"Observed DOI match rate (OpenAlex denominator): {both}/{oa_rows} = {oa_rate}.",
        f"Observed DOI match rate (Crossref denominator): {both}/{cr_rows} = {cr_rate}.",
        "These rates describe only the observed collection strategy; they are not global coverage claims.",
        "",
        "## Institution resolution",
        "",
        f"- Resolved Egyptian affiliation occurrences: {int(s.get('resolved_egyptian_affiliations', 0))}",
        f"- Unmatched Egyptian/unknown-country occurrences: {int(s.get('unmatched_affiliations', len(result.unmatched)))}",
        f"- Known foreign affiliation occurrences retained: {int(s.get('known_foreign_affiliations', 0))}",
        f"- Duplicate contributor mappings added: {int(s.get('duplicate_lineage_mappings_added', 0))}",
        f"- True rejects ignored (not mapped): {int(s.get('duplicate_lineage_true_rejects_ignored', 0))}",
        "",
        "## Field priority",
        "",
    ]
    for field, order in s["field_priority"].items():
        lines.append(f"- `{field}`: {' → '.join(order)}")
    lines.extend(["", "## Limitations", ""])
    for limitation in limitations or ("No additional limitations were supplied by the caller.",):
        lines.append(f"- {limitation}")
    if dataset_mode != "real":
        lines.extend(["", "> Non-real data: this report is not evidence of final research findings."])
    return "\n".join(lines) + "\n"


def _write_csv(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _overlaps(left: Path, right: Path) -> bool:
    return left == right or _within(left, right) or _within(right, left)


def _preflight_real_staging(
    paths: Mapping[str, Path],
    *,
    output_root: Path,
    project_root: Path,
    config_path: Path,
) -> dict[str, Path]:
    """Approve a nonofficial real staging bundle without weakening official guards."""

    context = SyntheticPaths.from_config(project_root, config_path, output_root)
    root = output_root.resolve()
    if any(_overlaps(root, protected) for protected in context.protected):
        raise OutputGuardError("Real staging root overlaps an official/configured protected location")
    if root.is_symlink() or any(parent.is_symlink() for parent in root.parents):
        raise OutputGuardError("Real staging root cannot traverse a symlink")
    approved: dict[str, Path] = {}
    seen: set[Path] = set()
    for name, target in paths.items():
        resolved = target.resolve()
        staging = resolved.with_name(resolved.name + ".staging")
        if resolved == root or not _within(resolved, root):
            raise OutputGuardError("Real staging target escapes the explicit staging root")
        if any(_overlaps(resolved, protected) or _overlaps(staging, protected) for protected in context.protected):
            raise OutputGuardError("Real staging target overlaps a protected location")
        if resolved in seen or staging in seen or resolved.is_symlink() or staging.exists() or staging.is_symlink():
            raise OutputGuardError("Real staging destinations conflict or have occupied staging paths")
        if resolved.exists() and not resolved.is_file():
            raise OutputGuardError("Real staging target is not a regular file")
        if any(parent.exists() and not parent.is_dir() for parent in resolved.parents):
            raise OutputGuardError("Real staging target has a non-directory parent")
        approved[name] = resolved
        seen.update({resolved, staging})
    return approved


def write_integration_outputs(
    result: IntegrationResult,
    output_root: str | Path,
    *,
    dataset_mode: str,
    limitations: Sequence[str] = (),
    project_root: str | Path = PROJECT_ROOT,
    config_path: str | Path = "config.yaml",
    approved_official_write: bool = False,
) -> dict[str, Path]:
    """Write an integration bundle only after every destination passes preflight."""

    root = Path(output_root).resolve()
    if dataset_mode not in {"synthetic", "pilot", "real"}:
        raise ValueError("dataset_mode must be real, synthetic, or pilot")
    paths = {
        "works": root / "data" / "interim" / "integrated_works.csv",
        "mapping": root / "data" / "interim" / "source_work_mapping.csv",
        "unmatched": root / "data" / "interim" / "unmatched_universities.csv",
        "report": root / "reports" / "integration_report.md",
    }
    report = build_integration_report(result, dataset_mode=dataset_mode, limitations=limitations)
    if dataset_mode != "real":
        guard = SyntheticPaths.from_config(Path(project_root), Path(config_path), root)
        approved = guard.preflight(paths)
        write_demo_outputs(approved, {
            "works": result.works.loc[:, INTEGRATED_COLUMNS],
            "mapping": result.mapping.loc[:, MAPPING_COLUMNS],
            "unmatched": result.unmatched.loc[:, UNMATCHED_COLUMNS],
            "report": report,
        })
        return approved
    project = Path(project_root).resolve()
    context = SyntheticPaths.from_config(project, Path(config_path), root)
    official_overlap = any(_overlaps(root, protected) for protected in context.protected)
    if not official_overlap:
        approved = _preflight_real_staging(
            paths, output_root=root, project_root=project, config_path=Path(config_path)
        )
        write_demo_outputs(approved, {
            "works": result.works.loc[:, INTEGRATED_COLUMNS],
            "mapping": result.mapping.loc[:, MAPPING_COLUMNS],
            "unmatched": result.unmatched.loc[:, UNMATCHED_COLUMNS],
            "report": report,
        })
        return approved
    if not approved_official_write:
        raise OutputGuardError("Official integration output requires explicit M6 approval")
    if root != project:
        raise OutputGuardError("Approved official output root must be the project root")
    _write_csv(result.works.loc[:, INTEGRATED_COLUMNS], paths["works"])
    _write_csv(result.mapping.loc[:, MAPPING_COLUMNS], paths["mapping"])
    _write_csv(result.unmatched.loc[:, UNMATCHED_COLUMNS], paths["unmatched"])
    paths["report"].parent.mkdir(parents=True, exist_ok=True)
    paths["report"].write_text(report, encoding="utf-8")
    return paths


def _read_csv_records(path: str | Path, *, expected_header: Sequence[str] | None = None) -> tuple[list[str], list[list[str]]]:
    csv_path = Path(path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader)
        except StopIteration:
            raise ValueError("CSV is empty and has no header") from None
        if not header or any(not name for name in header) or len(set(header)) != len(header):
            raise ValueError("CSV header contains empty or duplicate column names")
        if expected_header is not None and header != list(expected_header):
            raise ValueError("CSV must use the exact ordered 14-column cleaned-work schema")
        rows: list[list[str]] = []
        for record_number, row in enumerate(reader, start=2):
            if len(row) != len(header):
                raise ValueError(f"CSV record {record_number} has {len(row)} fields; expected {len(header)}")
            rows.append(row)
    return header, rows


def read_handoff_csv(path: str | Path) -> pd.DataFrame:
    header, rows = _read_csv_records(path)
    frame = pd.DataFrame(rows, columns=header, dtype="string")
    return frame.replace("", pd.NA)


def read_cleaned_csv(path: str | Path) -> pd.DataFrame:
    header, rows = _read_csv_records(path, expected_header=EXTRACT_COLUMNS)
    records: list[dict[str, Any]] = []
    for row_number, values in enumerate(rows, start=2):
        record: dict[str, Any] = {}
        for name, value in zip(header, values):
            if name == "citation_count":
                if value == "":
                    record[name] = None
                elif not re.fullmatch(r"(?:0|[1-9][0-9]*)", value):
                    raise ValueError(f"CSV record {row_number} citation_count is not a nonnegative integer")
                else:
                    record[name] = int(value)
            else:
                record[name] = None if value == "" else value
        records.append(record)
    frame = pd.DataFrame(records, columns=EXTRACT_COLUMNS)
    for column in EXTRACT_COLUMNS:
        if column != "citation_count":
            frame[column] = pd.array(frame[column], dtype="string")
    frame["citation_count"] = pd.array(frame["citation_count"], dtype="Int64")
    return frame


def read_openalex_ror_crosswalk(path: str | Path) -> dict[str, str]:
    frame = read_handoff_csv(path)
    required = {"openalex_institution_id", "ror_id"}
    if not required <= set(frame.columns):
        raise ValueError("Crosswalk requires openalex_institution_id and ror_id")
    if frame["openalex_institution_id"].dropna().duplicated().any():
        raise ValueError("Crosswalk OpenAlex institution IDs must be unique")
    matched = frame if "status" not in frame.columns else frame[frame["status"].fillna("matched") == "matched"]
    if matched["ror_id"].dropna().duplicated().any():
        raise ValueError("Matched crosswalk ROR IDs must be unique")
    output: dict[str, str] = {}
    for row in frame.itertuples(index=False):
        status = _string_or_none(getattr(row, "status", None))
        institution_id = _string_or_none(row.openalex_institution_id)
        ror_id = _string_or_none(row.ror_id)
        if status not in (None, "matched"):
            continue
        if not institution_id or not ror_id:
            raise ValueError("Matched crosswalk rows require both IDs")
        if not OPENALEX_INSTITUTION_PATTERN.fullmatch(institution_id):
            raise ValueError("Matched crosswalk institution ID is outside the OpenAlex namespace")
        output[institution_id] = ror_id
    return output


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline Member 2 DOI/ROR integration")
    parser.add_argument("--openalex", type=Path, required=True)
    parser.add_argument("--crossref", type=Path, required=True)
    parser.add_argument("--universities", type=Path, required=True)
    parser.add_argument("--duplicate-lineage", type=Path)
    parser.add_argument("--duplicate-payloads", type=Path)
    parser.add_argument("--openalex-ror-crosswalk", type=Path)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--dataset-mode", choices=("synthetic", "pilot", "real"), required=True)
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    parser.add_argument("--approved-official-write", action="store_true")
    args = parser.parse_args(argv)

    lineage = read_handoff_csv(args.duplicate_lineage) if args.duplicate_lineage else None
    payloads = read_handoff_csv(args.duplicate_payloads) if args.duplicate_payloads else None
    result = integrate_works(
        read_cleaned_csv(args.openalex),
        read_cleaned_csv(args.crossref),
        duplicate_lineage=lineage,
        duplicate_payloads=payloads,
    )
    crosswalk = read_openalex_ror_crosswalk(args.openalex_ror_crosswalk) if args.openalex_ror_crosswalk else None
    result = resolve_institutions(
        result,
        read_handoff_csv(args.universities),
        openalex_institution_to_ror=crosswalk,
    )
    outputs = write_integration_outputs(
        result,
        args.output_root,
        dataset_mode=args.dataset_mode,
        project_root=args.project_root,
        config_path=args.config,
        approved_official_write=args.approved_official_write,
    )
    print(f"Integrated {len(result.works)} works; report: {outputs['report']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
