"""Offline DOI integration, ROR resolution, lineage, and reporting for M2."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import pandas as pd

from src.collect import EXTRACT_COLUMNS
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


def validate_cleaned_source(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    """Validate M4's cleaned handoff without silently cleaning it again."""

    missing_columns = set(EXTRACT_COLUMNS) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"{source} cleaned input missing columns: {sorted(missing_columns)}")
    checked = frame.loc[:, EXTRACT_COLUMNS].copy()
    if checked.empty:
        raise ValueError(f"{source} cleaned input cannot be empty")
    labels = checked["source"].map(_string_or_none)
    if set(labels) != {source}:
        raise ValueError(f"{source} cleaned input has an invalid source label")
    ids = checked["source_id"].map(_string_or_none)
    if ids.isna().any() or ids.duplicated().any():
        raise ValueError(f"{source} source_id must be nonmissing and unique")
    checked["source_id"] = ids.astype("string")

    dois = checked["doi"].map(_string_or_none)
    non_null_doi = dois.dropna()
    if non_null_doi.duplicated().any():
        raise ValueError(f"{source} non-null DOI must be unique after cleaning")
    checked["doi"] = pd.array(dois, dtype="string")

    occurrence_owner: dict[str, str] = {}
    for row in checked.itertuples(index=False):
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


def _tagged_json_items(row: dict[str, Any] | None, field: str) -> list[Any]:
    if row is None or _missing(row.get(field)):
        return []
    value = _json_value(row[field], field)
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    output: list[Any] = []
    for item in values:
        if isinstance(item, dict):
            tagged = dict(item)
            tagged.setdefault("source", str(row["source"]))
            tagged.setdefault("source_id", str(row["source_id"]))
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
) -> IntegrationResult:
    """Outer-merge cleaned source works by non-null DOI only."""

    oa = validate_cleaned_source(openalex, "openalex")
    cr = validate_cleaned_source(crossref, "crossref")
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
        result = apply_duplicate_lineage(result, duplicate_lineage)
    return result


def apply_duplicate_lineage(
    result: IntegrationResult,
    lineage: pd.DataFrame,
) -> IntegrationResult:
    """Attach M4 duplicate occurrences/source IDs to their accepted survivor.

    Accepts the common columns in M4's row-change log or duplicate-affiliation
    handoff.  Rows without ``survivor_source_id`` are not contributing
    duplicates and are ignored.  Optional ``institutions`` and ``authorships``
    evidence is appended to the integrated work with source provenance.
    """

    required = {"source", "source_id", "raw_ref", "survivor_source_id"}
    if not required <= set(lineage.columns):
        raise ValueError(f"duplicate lineage missing columns: {sorted(required - set(lineage.columns))}")
    works = result.works.copy(deep=True)
    mapping = result.mapping.copy(deep=True)
    mapping_index = {
        (str(row.source), str(row.source_id)): index
        for index, row in mapping.iterrows()
    }
    work_index = {str(work_id): index for index, work_id in works["work_id"].items()}
    added_mappings = 0
    added_occurrences = 0

    for row in lineage.itertuples(index=False):
        source = _string_or_none(getattr(row, "source", None))
        source_id = _string_or_none(getattr(row, "source_id", None))
        survivor_id = _string_or_none(getattr(row, "survivor_source_id", None))
        if source not in {"openalex", "crossref"} or not source_id or not survivor_id:
            continue
        survivor_key = (source, survivor_id)
        if survivor_key not in mapping_index:
            raise ValueError(f"Duplicate survivor is not present in cleaned mapping: {survivor_key}")
        survivor_mapping = mapping.loc[mapping_index[survivor_key]]
        work_id = str(survivor_mapping["work_id"])
        refs = _raw_ref_objects(getattr(row, "raw_ref"), source_id)
        target_key = (source, source_id)

        if target_key in mapping_index:
            target_index = mapping_index[target_key]
            if str(mapping.at[target_index, "work_id"]) != work_id:
                raise ValueError("Duplicate source ID would map to conflicting works")
            existing_refs = _json_value(mapping.at[target_index, "raw_ref"], "mapping.raw_ref", nullable=False)
            existing_refs = existing_refs if isinstance(existing_refs, list) else [existing_refs]
            identities = {occurrence_key(ref, source_id=source_id) for ref in existing_refs}
            for ref in refs:
                identity = occurrence_key(ref, source_id=source_id)
                if identity not in identities:
                    existing_refs.append(ref)
                    identities.add(identity)
                    added_occurrences += 1
            mapping.at[target_index, "raw_ref"] = _json_dump(existing_refs)
        else:
            mapping.loc[len(mapping)] = {
                "source": source,
                "source_id": source_id,
                "work_id": work_id,
                "raw_ref": _json_dump(refs),
            }
            mapping_index[target_key] = len(mapping) - 1
            added_mappings += 1
            added_occurrences += len(refs)

        target_work_index = work_index[work_id]
        source_refs = _json_value(works.at[target_work_index, "source_refs"], "source_refs", nullable=False)
        identities = {
            occurrence_key(ref, source_id=_string_or_none(ref.get("source_id")) or source_id)
            for ref in source_refs
        }
        for ref in refs:
            identity = occurrence_key(ref, source_id=source_id)
            if identity not in identities:
                source_refs.append(ref)
                identities.add(identity)
        works.at[target_work_index, "source_refs"] = _json_dump(source_refs)

        for field in ("institutions", "authorships"):
            if field not in lineage.columns:
                continue
            value = getattr(row, field, None)
            if _missing(value):
                continue
            extra = _json_value(value, f"duplicate {field}")
            extra_values = extra if isinstance(extra, list) else [extra]
            current = _json_value(works.at[target_work_index, field], field, nullable=False)
            for item in extra_values:
                if isinstance(item, dict):
                    tagged = dict(item)
                    tagged.setdefault("source", source)
                    tagged.setdefault("source_id", source_id)
                    current.append(tagged)
                else:
                    current.append({"source": source, "source_id": source_id, "value": item})
            works.at[target_work_index, field] = _json_dump(current)

    if mapping.duplicated(["source", "source_id"]).any():
        raise ValueError("Duplicate lineage broke mapping primary-key uniqueness")
    occurrence_owner: dict[str, str] = {}
    for row in mapping.itertuples(index=False):
        for ref in _raw_ref_objects(row.raw_ref, str(row.source_id)):
            identity = occurrence_key(ref, source_id=str(row.source_id))
            previous = occurrence_owner.get(identity)
            if previous is not None and previous != str(row.work_id):
                raise ValueError("One duplicate occurrence maps to conflicting works")
            occurrence_owner[identity] = str(row.work_id)
    stats = {
        **result.stats,
        "mapping_rows": len(mapping),
        "duplicate_lineage_mappings_added": added_mappings,
        "duplicate_lineage_occurrences_added": added_occurrences,
    }
    return IntegrationResult(
        works=works,
        mapping=mapping.astype("string"),
        unmatched=result.unmatched.copy(),
        stats=stats,
    )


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
    oa_map = {str(key): str(value) for key, value in dict(openalex_institution_to_ror or {}).items()}

    ref_lookup: dict[tuple[str, str], str] = {}
    for row in result.mapping.itertuples(index=False):
        refs = _json_value(row.raw_ref, "mapping.raw_ref", nullable=False)
        first = refs[0] if isinstance(refs, list) and refs else refs
        ref_lookup[(str(row.source), str(row.source_id))] = _json_dump(first)

    works = result.works.copy(deep=True)
    unmatched_rows: list[dict[str, Any]] = []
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
            ror_id = _string_or_none(item.get("ror_id") or item.get("ror"))
            if ror_id is None and institution_id in oa_map:
                ror_id = oa_map[institution_id]
                item["ror_id"] = ror_id
            country = _string_or_none(item.get("country_code"))
            country = country.upper() if country else None
            university_id = ror_to_university.get(ror_id) if ror_id else None
            if university_id:
                item["university_id"] = university_id
                resolved += 1
            elif country and country != "EG":
                known_foreign += 1
            else:
                if ror_id:
                    reason = "unmapped_id" if country == "EG" else "unknown_country"
                else:
                    reason = "missing_id" if country == "EG" else "unknown_country"
                unmatched_rows.append({
                    "work_id": str(row["work_id"]),
                    "source": source,
                    "source_id": source_id or None,
                    "raw_ref": ref_lookup.get((source, source_id)),
                    "affiliation_locator": f"/institutions/{position}",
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
        "",
        f"Observed DOI match rate (OpenAlex denominator): {both}/{oa_rows} = {both / oa_rows:.2%}.",
        f"Observed DOI match rate (Crossref denominator): {both}/{cr_rows} = {both / cr_rows:.2%}.",
        "These rates describe only the observed collection strategy; they are not global coverage claims.",
        "",
        "## Institution resolution",
        "",
        f"- Resolved Egyptian affiliation occurrences: {int(s.get('resolved_egyptian_affiliations', 0))}",
        f"- Unmatched Egyptian/unknown-country occurrences: {int(s.get('unmatched_affiliations', len(result.unmatched)))}",
        f"- Known foreign affiliation occurrences retained: {int(s.get('known_foreign_affiliations', 0))}",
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


def write_integration_outputs(
    result: IntegrationResult,
    output_root: str | Path,
    *,
    dataset_mode: str,
    limitations: Sequence[str] = (),
) -> dict[str, Path]:
    """Write one isolated integration bundle; synthetic/pilot must live in demo/."""

    root = Path(output_root).resolve()
    if dataset_mode != "real" and "demo" not in {part.lower() for part in root.parts}:
        raise ValueError("Synthetic and pilot outputs must be isolated under demo/")
    paths = {
        "works": root / "data" / "interim" / "integrated_works.csv",
        "mapping": root / "data" / "interim" / "source_work_mapping.csv",
        "unmatched": root / "data" / "interim" / "unmatched_universities.csv",
        "report": root / "reports" / "integration_report.md",
    }
    _write_csv(result.works.loc[:, INTEGRATED_COLUMNS], paths["works"])
    _write_csv(result.mapping.loc[:, MAPPING_COLUMNS], paths["mapping"])
    _write_csv(result.unmatched.loc[:, UNMATCHED_COLUMNS], paths["unmatched"])
    paths["report"].parent.mkdir(parents=True, exist_ok=True)
    paths["report"].write_text(
        build_integration_report(result, dataset_mode=dataset_mode, limitations=limitations),
        encoding="utf-8",
    )
    return paths


def read_cleaned_csv(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype="string", keep_default_na=False, encoding="utf-8-sig").replace("", pd.NA)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline Member 2 DOI/ROR integration")
    parser.add_argument("--openalex", type=Path, required=True)
    parser.add_argument("--crossref", type=Path, required=True)
    parser.add_argument("--universities", type=Path, required=True)
    parser.add_argument("--duplicate-lineage", type=Path)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--dataset-mode", choices=("synthetic", "pilot", "real"), required=True)
    args = parser.parse_args(argv)

    lineage = read_cleaned_csv(args.duplicate_lineage) if args.duplicate_lineage else None
    result = integrate_works(
        read_cleaned_csv(args.openalex),
        read_cleaned_csv(args.crossref),
        duplicate_lineage=lineage,
    )
    result = resolve_institutions(result, read_cleaned_csv(args.universities))
    outputs = write_integration_outputs(result, args.output_root, dataset_mode=args.dataset_mode)
    print(f"Integrated {len(result.works)} works; report: {outputs['report']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
