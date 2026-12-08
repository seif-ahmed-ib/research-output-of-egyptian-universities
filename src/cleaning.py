"""Project 23 / Member 4: cleaning, deduplication and university matching.

Offline and deterministic: no network access, no interactive prompts and no
file writes at import time. Original values are never overwritten silently:
every transformation is returned as a row-change event (reports/row_change_log.csv
contract) and every excluded record as a rejected disposition (data/rejected
contract). Nothing here generates work_id, integrates OpenAlex with Crossref or
writes work_university links; those belong to M2 and M5.
"""
from __future__ import annotations

import csv
import datetime
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

import pandas as pd
from rapidfuzz import fuzz

from src.raw_ref import RawRefError, canonical_raw_ref as _canonical_file_locator, occurrence_key, strict_json_loads
from src.text_processing import normalize_name_for_matching  # M3's approved matching normalizer

# ---------------------------------------------------------------- contracts
WORK_SOURCES = ("openalex", "crossref")
WORK_COLUMNS = [
    "source", "source_id", "doi", "title", "raw_date", "work_type",
    "authorships", "institutions", "countries", "abstract_inverted_index",
    "citation_count", "topics", "publisher", "raw_ref",
]
JSON_COLUMNS = ["authorships", "institutions", "countries", "abstract_inverted_index", "topics"]
TEXT_COLUMNS = ["title", "work_type", "publisher"]
REJECT_COLUMNS = ["source", "record_id", "raw_ref", "step", "reject_reason", "record_payload"]
EVENT_COLUMNS = [
    "change_id", "step_index", "source", "source_id", "raw_ref", "step", "column",
    "before_value", "after_value", "reason", "survivor_source_id", "survivor_raw_ref",
]
CHANGELOG_COLUMNS = ["step", "column", "rule", "rows_affected", "before_example", "after_example"]
STATS_COLUMNS = ["source", "column", "metric", "stage", "value", "denominator"]
HANDOFF_COLUMNS = [
    "source", "source_id", "raw_ref", "survivor_source_id", "survivor_raw_ref",
    "institutions", "authorships", "survivor_institutions", "survivor_authorships",
    "duplicate_reason",
]
CONFLICT_COLUMNS = ["source", "group_key", "conflict_type", "raw_refs", "values", "decision_status"]
MATCH_COLUMNS = [
    "name", "normalized_name", "ror_id", "match_method", "score", "status",
    "review_notes", "raw_ref", "score_margin", "review_decision",
]
UNIVERSITY_COLUMNS = [
    "university_id", "ror_id", "name_ar", "name_en", "founding_year",
    "university_group", "country_code", "raw_ref",
]
UNIVERSITY_GROUPS = ("Public", "Private", "National", "Unknown")
MATCH_STATUSES = ("accepted", "ambiguous", "unmatched", "rejected")
MATCH_METHODS = ("exact", "normalized_exact", "alias", "acronym", "fuzzy", "manual", "unmatched")
DECISION_COLUMNS = ["raw_ref", "ror_id", "decision", "reviewer", "reviewed_on", "reason"]
REVIEW_STATUSES_ELIGIBLE_FOR_SUGGESTION = ("accepted", "needs_review")
REVIEW_STATUSES_KEPT_AS_EVIDENCE = ("accepted", "needs_review", "excluded")

# Provisional review trigger from the team plan; not an approved acceptance rule.
DEFAULT_FUZZY_THRESHOLD = 90.0
DEFAULT_FUZZY_MARGIN = 5.0

# Fixed order of rule steps; written as step_index in row_change_log.
STEP_INDEX = {
    "validation": 1, "doi": 2, "json": 3, "text": 4, "citation": 5,
    "dedup_occurrence": 6, "dedup_source_id": 7, "dedup_doi": 8,
    "university_metadata": 1, "university_matching": 2,
}

# ---------------------------------------------------------------- primitives


def _raw_text(value: Any) -> str | None:
    """Original cell text. None only for true missing values (None/NaN/NA)."""
    if value is None:
        return None
    if not isinstance(value, (list, dict, tuple, set)):
        try:
            if pd.isna(value):
                return None
        except (TypeError, ValueError):
            pass
    if isinstance(value, str):
        return value
    if isinstance(value, (list, dict)):
        return canonical_json(value)
    return str(value)


def is_missing(value: Any) -> bool:
    """Missing = true null, or a blank/whitespace-only cell."""
    text = _raw_text(value)
    return text is None or text.strip() == ""


def canonical_json(value: Any) -> str:
    """Compact JSON with sorted keys and UTF-8 text (contract: no Python repr)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def normalize_name(value: Any) -> str | None:
    """Matching key only; delegates to M3's approved normalizer. Originals are kept."""
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None
    return normalize_name_for_matching(text)


DOI_PREFIX_RE = re.compile(r"^(?:(?:https?://)?(?:dx\.)?doi\.org/|doi:\s*)", re.IGNORECASE)
# Syntax only: "10." + 4-9 digit registrant + "/" + suffix without whitespace.
# Syntax validity does not prove that a DOI is registered.
DOI_SYNTAX_RE = re.compile(r"10\.[0-9]{4,9}/\S+")


def normalize_doi(value: Any) -> tuple[str | None, str]:
    """Return (normalized DOI or None, status).

    Steps: strip outer whitespace, remove a known DOI URL/prefix, lowercase, then
    validate syntax. Internal whitespace is never deleted; such values are
    reported as invalid_syntax. Status: missing | valid_syntax | invalid_syntax.
    """
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None, "missing"
    cleaned = DOI_PREFIX_RE.sub("", text.strip(), count=1).strip().lower()
    if DOI_SYNTAX_RE.fullmatch(cleaned):
        return cleaned, "valid_syntax"
    return None, "invalid_syntax"


def parse_citation(value: Any) -> tuple[int | None, str]:
    """Non-negative integer or null. Fractions, signs, text and '5.0' are invalid."""
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None, "missing"
    text = text.strip()
    if not re.fullmatch(r"[0-9]+", text):
        return None, "invalid"
    return int(text), "valid"


JSON_EXPECTED_TYPE = {
    "authorships": list, "institutions": list, "countries": list,
    "topics": list, "abstract_inverted_index": dict,
}


def parse_json_cell(value: Any, expect: type | None = None) -> tuple[str | None, str]:
    """Return (canonical JSON text, status) with status missing | valid | invalid_json.

    Strict: duplicate keys, NaN/Infinity and any container other than `expect` are
    invalid. A JSON literal null is a missing value; known empty [] / {} are kept.
    """
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None, "missing"
    try:
        obj = strict_json_loads(text)
    except (ValueError, RawRefError):
        return None, "invalid_json"
    if obj is None:
        return None, "missing"
    if expect is not None and not isinstance(obj, expect):
        return None, "invalid_json"
    return canonical_json(obj), "valid"


def parse_raw_ref(value: Any) -> tuple[str | None, str]:
    """Occurrence identity = file + locator (+ optional source_id), validated by src.raw_ref."""
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None, "missing"
    try:
        obj = strict_json_loads(text)
        if not isinstance(obj, dict) or not {"file", "locator"} <= obj.keys() or \
                obj.keys() - {"file", "locator", "source_id"}:
            return None, "invalid"
        _canonical_file_locator(obj["file"], obj["locator"])
        if "source_id" in obj and (not isinstance(obj["source_id"], str) or not obj["source_id"].strip()):
            return None, "invalid"
    except (ValueError, RawRefError):
        return None, "invalid"
    return canonical_json(obj), "valid"


def require_columns(frame: pd.DataFrame, columns: Iterable[str], name: str) -> None:
    missing = [c for c in columns if c not in frame.columns]
    if missing:
        raise ValueError(f"{name} is missing required column(s): {missing}")


def read_csv_text(path: str | Path, *, expected_columns: list[str] | None = None) -> pd.DataFrame:
    """Read a UTF-8 CSV with every value as text and optionally enforce its exact schema.

    Only empty cells are missing; strings such as 'NA', 'None' or 'nan' stay as
    text so they can be detected as invalid values instead of silently vanishing.
    Duplicate headers, ragged records and (when supplied) any missing, extra or
    reordered columns are refused before a DataFrame is returned.
    """
    path = Path(path)
    with open(path, newline="", encoding="utf-8-sig") as fh:
        records = list(csv.reader(fh))
    if not records:
        raise ValueError(f"{path.name}: file is empty (no header row)")
    header = records[0]
    if expected_columns is not None and header != list(expected_columns):
        raise ValueError(
            f"{path.name}: columns must exactly match the required order "
            f"{list(expected_columns)!r}; got {header!r}")
    if any(not h.strip() for h in header):
        raise ValueError(f"{path.name}: header contains a blank column name")
    duplicated = sorted({h for h in header if header.count(h) > 1})
    if duplicated:
        raise ValueError(f"{path.name}: duplicate header(s) {duplicated}")
    for number, row in enumerate(records[1:], start=2):
        if len(row) != len(header):
            raise ValueError(
                f"{path.name}: record {number} has {len(row)} field(s), header has {len(header)}")
    frame = pd.DataFrame(records[1:], columns=header, dtype=object)
    return frame.mask(frame == "")


# ---------------------------------------------------------------- work cleaning


@dataclass
class WorkCleaningResult:
    source: str
    cleaned: pd.DataFrame
    rejected: pd.DataFrame
    events: list[dict]
    handoff: pd.DataFrame
    conflicts: pd.DataFrame
    stats: pd.DataFrame


def _event(events: list[dict], rec: dict, step: str, column: str, before: Any, after: Any,
           reason: str, survivor: dict | None = None) -> None:
    events.append({
        "step": step, "column": column, "source": rec["source"],
        "source_id": rec["orig"]["source_id"], "raw_ref": rec["raw_ref_key"],
        "before_value": before, "after_value": after, "reason": reason,
        "survivor_source_id": survivor["orig"]["source_id"] if survivor else None,
        "survivor_raw_ref": survivor["raw_ref_key"] if survivor else None,
    })


def _reject(rec: dict, step: str, reason: str) -> None:
    rec["rejected"] = (step, reason)


def _active(recs: list[dict]) -> list[dict]:
    return [r for r in recs if r["rejected"] is None]


def _completeness(values: Mapping[str, Any]) -> int:
    return sum(0 if is_missing(values[c]) else 1 for c in WORK_COLUMNS)


def _survivor_key(rec: dict) -> tuple[int, str]:
    # Deterministic: most non-missing fields first, then canonical raw_ref (input-independent).
    return (-_completeness(rec["v"]), rec["raw_ref_key"])


def _handoff_payload_problem(record: dict) -> list[str]:
    """Return fields that cannot safely cross the M2 handoff boundary.

    Only valid JSON arrays qualify. An explicit [] is valid; blank/missing,
    JSON null, malformed JSON, or a non-array value is not.
    """
    problems = []
    for column in ("institutions", "authorships"):
        raw = record["orig"].get(column)
        try:
            value = strict_json_loads(raw) if isinstance(raw, str) else None
        except (ValueError, RawRefError):
            value = None
        if not isinstance(value, list):
            problems.append(column)
        elif column == "institutions" and not _affiliation_coordinates_valid(value, record["source"]):
            problems.append(column)
    return problems


def _affiliation_coordinates_valid(items: list, source: str) -> bool:
    oa = source == "openalex"
    parent, child = ("authorships", "institutions") if oa else ("author", "affiliation")
    seen = {}
    for item in items:
        if not isinstance(item, dict):
            return False
        locator = item.get("affiliation_locator")
        if locator is None or (isinstance(locator, str) and not locator.strip()):
            i, j = item.get("author_index"), item.get("institution_index" if oa else "affiliation_index")
            if type(i) is not int or type(j) is not int:
                return False
            locator = f"/{parent}/{i}/{child}/{j}"
        if not isinstance(locator, str) or not re.fullmatch(fr"/{parent}/[0-9]+/{child}/[0-9]+", locator.strip()):
            return False
        locator = locator.strip()
        payload = {k: v for k, v in item.items()
                   if k not in {"source", "source_id", "contributor_raw_ref", "affiliation_locator"}}
        if locator in seen and seen[locator] != canonical_json(payload):
            return False
        seen[locator] = canonical_json(payload)
    return True


def _handoff_row(dup: dict, survivor: dict, reason: str) -> dict:
    return {
        "source": dup["source"], "source_id": dup["orig"]["source_id"], "raw_ref": dup["raw_ref_key"],
        "survivor_source_id": survivor["orig"]["source_id"], "survivor_raw_ref": survivor["raw_ref_key"],
        "institutions": dup["orig"]["institutions"], "authorships": dup["orig"]["authorships"],
        "survivor_institutions": survivor["orig"]["institutions"],
        "survivor_authorships": survivor["orig"]["authorships"],
        "duplicate_reason": reason,
    }


def _physical_records(recs: list[dict], events: list[dict], conflicts: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for rec in recs:
        ref, status = parse_raw_ref(rec["orig"]["raw_ref"])
        if status == "valid":
            groups.setdefault(occurrence_identity(ref), []).append(rec)

    copies = set()
    for key, group in groups.items():
        if len(group) == 1:
            continue
        ordered = sorted(group, key=lambda rec: canonical_json(rec["orig"]))
        representative = ordered[0]
        signatures = {(canonical_json({k: v for k, v in rec["orig"].items() if k != "raw_ref"}),
                       rec["rejected"]) for rec in ordered}
        if len(signatures) > 1:
            _reject(representative, "dedup_occurrence", "conflicting_duplicate_occurrence_raw_ref")
            conflicts.append({
                "source": representative["source"], "group_key": key,
                "conflict_type": "incompatible_occurrence_copies", "raw_refs": canonical_json([key]),
                "values": canonical_json([rec["orig"] for rec in ordered]),
                "decision_status": "physical occurrence quarantined; no accepted representative",
            })
        for rec in ordered[1:]:
            copies.add(rec["pos"])
            _event(events, rec, "dedup_occurrence", "__record__", rec["orig"], None,
                   "additional input copy of one physical occurrence")
    return [rec for rec in recs if rec["pos"] not in copies]


def _component_conflict(group: list[dict]) -> str | None:
    """Conflict type for a linked group, named after the link that is in conflict."""
    dois = [r["v"]["doi"] for r in group if r["v"]["doi"]]
    if len(set(dois)) > 1:
        return "different_doi_for_same_source_id" if _shared_source_id(group) else "different_doi_within_linked_group"
    titles = {normalize_name(r["v"]["title"]) for r in group} - {None}
    if len(titles) > 1:
        if len(set(dois)) == 1 and len(dois) > 1:
            return "different_title_for_same_doi"
        return "different_title_for_same_source_id" if _shared_source_id(group) else "different_title_within_linked_group"
    return None


def _shared_source_id(group: list[dict]) -> bool:
    ids = [r["orig"]["source_id"] for r in group]
    return len(set(ids)) < len(ids)


def _group_key(group: list[dict]) -> str:
    """Readable key for a linked group: the shared DOI, else the shared source_id."""
    dois = [r["v"]["doi"] for r in group if r["v"]["doi"]]
    shared_doi = sorted({d for d in dois if dois.count(d) > 1})
    if shared_doi:
        return f"doi={shared_doi[0]}"
    ids = [r["orig"]["source_id"] for r in group]
    shared_id = sorted({i for i in ids if ids.count(i) > 1})
    if shared_id:
        return f"source_id={shared_id[0]}"
    return "linked=" + "|".join(sorted(str(i) for i in ids))


def _conflict_reason(conflict: str) -> str:
    return "conflicting_duplicate_doi_within_source" if "doi" in conflict else "conflicting_duplicate_source_id"


def _link_dedup(recs: list[dict], *, events: list[dict], handoff: list[dict],
                conflicts: list[dict], source: str) -> None:
    """Group occurrences that share a source_id or a non-null DOI (transitively).

    Missing DOIs never link two occurrences. Each linked group keeps one survivor;
    every other occurrence is rejected with a pointer to it. Incompatible groups are
    quarantined as conflicts. A DOI missing on the survivor is taken from the group
    only when the group has exactly one DOI.
    """
    active = _active(recs)
    parent = list(range(len(active)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    by_sid: dict[str, list[int]] = {}
    by_doi: dict[str, list[int]] = {}
    for i, rec in enumerate(active):
        by_sid.setdefault(rec["orig"]["source_id"], []).append(i)
        if rec["v"]["doi"]:
            by_doi.setdefault(rec["v"]["doi"], []).append(i)
    for bucket in list(by_sid.values()) + list(by_doi.values()):
        for j in bucket[1:]:
            union(bucket[0], j)

    components: dict[int, list[dict]] = {}
    for i, rec in enumerate(active):
        components.setdefault(find(i), []).append(rec)

    for members in components.values():
        if len(members) < 2:
            continue
        conflict = _component_conflict(members)
        if conflict:
            for rec in members:
                _reject(rec, "dedup_doi" if "doi" in conflict else "dedup_source_id", _conflict_reason(conflict))
            conflicts.append({
                "source": source,
                "group_key": _group_key(members),
                "conflict_type": conflict,
                "raw_refs": canonical_json([r["raw_ref_key"] for r in members]),
                "values": canonical_json(sorted({r["v"]["doi"] or "" for r in members})),
                "decision_status": "pending_team_decision; all occurrences quarantined in rejected",
            })
            continue
        problems = {rec["occ_key"]: fields for rec in members
                    if (fields := _handoff_payload_problem(rec))}
        if problems:
            ordered = sorted(members, key=lambda rec: rec["occ_key"])
            for rec in ordered:
                _reject(rec, "dedup_doi", "incomplete_affiliation_handoff_payload")
            conflicts.append({
                "source": source, "group_key": _group_key(members),
                "conflict_type": "incomplete_affiliation_handoff_payload",
                "raw_refs": canonical_json([rec["raw_ref_key"] for rec in ordered]),
                "values": canonical_json({"invalid_fields": problems,
                                          "originals": [rec["orig"] for rec in ordered]}),
                "decision_status": "entire component quarantined pending review; no contributor edges",
            })
            continue
        ordered = sorted(members, key=_survivor_key)
        survivor = ordered[0]
        group_dois = {r["v"]["doi"] for r in members if r["v"]["doi"]}
        if survivor["v"]["doi"] is None and len(group_dois) == 1:
            (doi,) = group_dois
            _event(events, survivor, "dedup_doi", "doi", None, doi,
                   "DOI carried from a linked occurrence of the same work", None)
            survivor["v"]["doi"] = doi
        for dup in ordered[1:]:
            if dup["orig"]["source_id"] == survivor["orig"]["source_id"]:
                step, reason = "dedup_source_id", "duplicate_source_id"
            elif dup["v"]["doi"] and dup["v"]["doi"] == survivor["v"]["doi"]:
                step, reason = "dedup_doi", "duplicate_doi_within_source"
            else:
                step, reason = "dedup_doi", "duplicate_linked_work"
            _reject(dup, step, reason)
            dup["survivor"] = survivor
            _event(events, dup, step, "__record__", dup["raw_ref_key"], survivor["raw_ref_key"],
                   f"{reason}: kept survivor {survivor['orig']['source_id']}", survivor)
            handoff.append(_handoff_row(dup, survivor, reason))


def _title_conflict(group: list[dict]) -> str | None:
    titles = {normalize_name(r["v"]["title"]) for r in group} - {None}
    return "different_title_for_same_doi" if len(titles) > 1 else None


def clean_work_frame(frame: pd.DataFrame, source: str, *, invalid_doi_action: str = "null",
                     pre_extraction_rejected: int | None = None) -> WorkCleaningResult:
    """Clean one source's occurrence table (14-column contract).

    Rule order is fixed (see STEP_INDEX): validation, DOI, JSON, text, citation,
    occurrence duplicates, source_id duplicates, DOI duplicates. Each occurrence
    ends either in `cleaned` or in `rejected` exactly once.
    """
    if source not in WORK_SOURCES:
        raise ValueError(f"source must be one of {WORK_SOURCES}, got {source!r}")
    if invalid_doi_action not in {"null", "reject"}:
        raise ValueError("invalid_doi_action must be 'null' or 'reject'")
    if list(frame.columns) != WORK_COLUMNS:
        raise ValueError(
            f"{source} extract columns must exactly match the 14-column contract "
            f"in order; expected {WORK_COLUMNS!r}, got {list(frame.columns)!r}")

    recs: list[dict] = []
    for pos, row in enumerate(frame[WORK_COLUMNS].to_dict("records")):
        orig = {c: _raw_text(row[c]) for c in WORK_COLUMNS}
        raw_key, _ = parse_raw_ref(orig["raw_ref"])
        occ_key = None
        if raw_key is not None:
            try:
                occ_key = occurrence_key(orig["raw_ref"], source_id=orig["source_id"])
            except RawRefError:
                occ_key = None
        recs.append({
            "pos": pos, "source": source, "orig": orig, "v": dict(orig),
            "raw_ref_key": raw_key or orig["raw_ref"] or "", "occ_key": occ_key,
            "text_ids": all(isinstance(row[c], str) or is_missing(row[c]) for c in ("source_id", "raw_ref")),
            "rejected": None, "survivor": None,
        })

    events: list[dict] = []
    handoff: list[dict] = []
    conflicts: list[dict] = []

    # 1. validation: occurrence identity, source label, occurrence key
    for rec in recs:
        o = rec["orig"]
        _, ref_status = parse_raw_ref(o["raw_ref"])
        label = (o["source"] or "").strip()
        if ref_status != "valid":
            _reject(rec, "validation", f"invalid_raw_ref ({ref_status})")
        elif not rec["text_ids"]:
            _reject(rec, "validation", "non_text_identifier (source_id and raw_ref must be strings)")
        elif rec["occ_key"] is None:
            _reject(rec, "validation", "raw_ref_source_id_mismatch")
        elif label != source:
            _reject(rec, "validation", "source_label_mismatch" if label else "missing_source_label")
        elif is_missing(o["source_id"]):
            _reject(rec, "validation", "missing_source_id")
        else:
            canonical = rec["raw_ref_key"]
            if canonical != o["raw_ref"]:
                _event(events, rec, "validation", "raw_ref", o["raw_ref"], canonical,
                       "raw_ref canonicalized (sorted keys, compact JSON)")
            rec["v"]["source"] = source
            rec["v"]["raw_ref"] = canonical

    before_rows = [rec["orig"] for rec in recs]
    recs = _physical_records(recs, events, conflicts)

    # 2. DOI: strip URL/prefix/whitespace, lowercase, syntax check
    for rec in _active(recs):
        o, v = rec["orig"], rec["v"]
        norm, status = normalize_doi(o["doi"])
        if status == "invalid_syntax":
            if invalid_doi_action == "reject":
                _reject(rec, "doi", "invalid_doi_syntax")
                continue
            v["doi"] = None
            _event(events, rec, "doi", "doi", o["doi"], None,
                   "malformed DOI set to null; original value kept in before_value")
        elif status == "missing":
            v["doi"] = None
            if o["doi"] is not None:
                _event(events, rec, "doi", "doi", o["doi"], None, "blank cell set to null")
        else:
            v["doi"] = norm
            if norm != o["doi"]:
                _event(events, rec, "doi", "doi", o["doi"], norm,
                       "normalized DOI: removed URL/prefix/outer whitespace, lowercased")

    # 3. JSON columns and raw_date (raw_date stays as the source wrote it; M5 parses it)
    for rec in _active(recs):
        o, v = rec["orig"], rec["v"]
        for col in JSON_COLUMNS:
            text, status = parse_json_cell(o[col], JSON_EXPECTED_TYPE.get(col))
            if status == "invalid_json":
                v[col] = None
                _event(events, rec, "json", col, o[col], None, "invalid JSON set to null")
            elif status == "missing":
                v[col] = None
                if o[col] is not None:
                    _event(events, rec, "json", col, o[col], None, "blank cell set to null")
            else:
                v[col] = text
                if text != o[col]:
                    _event(events, rec, "json", col, o[col], text,
                           "canonical JSON: sorted keys, compact separators")
        v["raw_date"] = None if is_missing(o["raw_date"]) else o["raw_date"]
        if o["raw_date"] is not None and v["raw_date"] is None:
            _event(events, rec, "json", "raw_date", o["raw_date"], None, "blank cell set to null")

    # 4. text fields: blank becomes null; content is never edited
    for rec in _active(recs):
        o, v = rec["orig"], rec["v"]
        for col in TEXT_COLUMNS:
            if is_missing(o[col]):
                v[col] = None
                if o[col] is not None:
                    _event(events, rec, "text", col, o[col], None, "blank cell set to null")
            else:
                v[col] = o[col]

    # 5. citation_count: non-negative integer or null (never zero as a substitute)
    for rec in _active(recs):
        o, v = rec["orig"], rec["v"]
        value, status = parse_citation(o["citation_count"])
        if status == "invalid":
            v["citation_count"] = None
            _event(events, rec, "citation", "citation_count", o["citation_count"], None,
                   "citation_count must be a non-negative integer; set to null")
        else:
            v["citation_count"] = value
            if status == "missing" and o["citation_count"] is not None:
                _event(events, rec, "citation", "citation_count", o["citation_count"], None,
                       "blank cell set to null")

    # 7-8. linked works: same source_id or same non-null DOI, transitively, one survivor each
    _link_dedup(recs, events=events, handoff=handoff, conflicts=conflicts, source=source)

    survivors = _active(recs)
    cleaned_rows = []
    for rec in survivors:
        row = {c: rec["v"][c] for c in WORK_COLUMNS}
        row["source"] = source
        row["source_id"] = rec["orig"]["source_id"]
        row["raw_ref"] = rec["raw_ref_key"]
        cleaned_rows.append(row)
    cleaned = _to_work_frame(cleaned_rows)
    rejected = _rejects_frame(recs)
    validate_cleaned_works(cleaned, source)

    handoff_df = pd.DataFrame(handoff, columns=HANDOFF_COLUMNS)
    conflicts_df = pd.DataFrame(conflicts, columns=CONFLICT_COLUMNS)
    stats = build_work_stats(source, before_rows, cleaned, rejected, pre_extraction_rejected,
                             extra_copies=len(before_rows) - len(recs))
    invalid_refs = sum(parse_raw_ref(rec["orig"]["raw_ref"])[1] != "valid" for rec in recs)
    copies = len(before_rows) - len(recs)
    metrics = {"input_rows": len(before_rows), "extra_copy_rows": copies,
               "unique_physical_identities": len(recs) - invalid_refs, "invalid_ref_rows": invalid_refs,
               "removed_contributors": len(handoff), "genuine_physical_rejects": len(rejected) - len(handoff) - invalid_refs}
    stats = pd.concat([stats, pd.DataFrame([
        dict(source=source, column="__record__", metric=name, stage="after", value=value,
             denominator=len(before_rows)) for name, value in metrics.items()
    ])], ignore_index=True)
    return WorkCleaningResult(source, cleaned, rejected, events, handoff_df, conflicts_df, stats)


def _to_work_frame(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=WORK_COLUMNS)
    frame["citation_count"] = pd.array(
        [None if pd.isna(v) else int(v) for v in frame["citation_count"].tolist()], dtype="Int64")
    return frame


def _rejects_frame(recs: list[dict]) -> pd.DataFrame:
    rows = []
    for rec in recs:
        if rec["rejected"] is None:
            continue
        step, reason = rec["rejected"]
        payload = {k: v for k, v in rec["orig"].items() if v is not None}
        rows.append({
            "source": rec["source"], "record_id": rec["orig"]["source_id"] or "",
            "raw_ref": rec["raw_ref_key"], "step": step, "reject_reason": reason,
            "record_payload": canonical_json(payload),
        })
    return pd.DataFrame(rows, columns=REJECT_COLUMNS)


def validate_cleaned_works(cleaned: pd.DataFrame, source: str) -> None:
    """Pre-write checks (contract §4.4). Raises ValueError; nothing is written on failure."""
    problems = []
    if list(cleaned.columns) != WORK_COLUMNS:
        problems.append("columns differ from the 14-column contract")
    if len(cleaned) and not (cleaned["source"] == source).all():
        problems.append("source label mismatch in cleaned rows")
    if cleaned["source_id"].map(is_missing).any():
        problems.append("missing source_id in cleaned rows")
    if cleaned["source_id"].duplicated().any():
        problems.append("source_id not unique within source (PK violation)")
    dois = cleaned["doi"].dropna()
    if dois.duplicated().any():
        problems.append("non-null DOI not unique within source")
    refs = cleaned["raw_ref"].map(lambda v: parse_raw_ref(v)[1])
    if (refs != "valid").any():
        problems.append("raw_ref not a valid file+locator object")
    cites = cleaned["citation_count"].dropna()
    if (cites.astype("int64") < 0).any():
        problems.append("negative citation_count")
    if problems:
        raise ValueError(f"cleaned {source} works failed validation: {problems}")


# ---------------------------------------------------------------- work statistics


def _stage_values(rows: list[dict], column: str) -> list[str | None]:
    return [_raw_text(r.get(column)) for r in rows]


def build_work_stats(source: str, before: list[dict], cleaned: pd.DataFrame,
                     rejected: pd.DataFrame, pre_extraction_rejected: int | None, *,
                     extra_copies: int = 0) -> pd.DataFrame:
    """Long-form before/after statistics (reports/cleaning_stats.csv contract).

    Percent metrics are count/denominator*100 with the denominator stated; a
    missing denominator yields null, never zero. Reconciliation (per source):
    extracted occurrences = retained + rejected, each occurrence counted once.
    """
    after = cleaned.to_dict("records")
    out: list[dict] = []

    def add(column: str, metric: str, stage: str, value: Any, denominator: int | None) -> None:
        out.append({"source": source, "column": column, "metric": metric, "stage": stage,
                    "value": value, "denominator": denominator})

    stages = (("before", before), ("after", after))
    for stage, rows in stages:
        n = len(rows)
        for col in WORK_COLUMNS:
            texts = _stage_values(rows, col)
            missing = sum(1 for t in texts if t is None or t.strip() == "")
            add(col, "missing_count", stage, missing, n)
            add(col, "missing_pct", stage, round(missing / n * 100, 3) if n else None, n)
            present = [t for t in texts if t is not None and t.strip() != ""]
            if col == "doi":
                norms = [normalize_doi(t) for t in present]
                add(col, "invalid_count", stage, sum(s == "invalid_syntax" for _, s in norms), len(present))
                valid = [d for d, s in norms if s == "valid_syntax"]
                add(col, "duplicate_valid_rows", stage, int(pd.Series(valid).duplicated(keep=False).sum()) if valid else 0,
                    len(valid))
            elif col in JSON_COLUMNS:
                add(col, "invalid_count", stage,
                    sum(parse_json_cell(t, JSON_EXPECTED_TYPE.get(col))[1] == "invalid_json" for t in present),
                    len(present))
            elif col == "citation_count":
                parsed = [parse_citation(t) for t in present]
                add(col, "invalid_count", stage, sum(s == "invalid" for _, s in parsed), len(present))
                numbers = [v for v, s in parsed if s == "valid"]
                if numbers:
                    series = pd.Series(numbers, dtype="float64")
                    add(col, "min", stage, float(series.min()), len(numbers))
                    add(col, "median", stage, float(series.median()), len(numbers))
                    add(col, "max", stage, float(series.max()), len(numbers))
            elif col == "raw_ref":
                add(col, "invalid_count", stage, sum(parse_raw_ref(t)[1] != "valid" for t in present),
                    len(present))
            elif col == "source_id":
                add(col, "duplicate_rows", stage, int(pd.Series(present).duplicated(keep=False).sum()), len(present))
    n_before, n_after, n_rejected = len(before), len(after), len(rejected)
    add("__record__", "extracted_occurrences", "before", n_before, n_before)
    add("__record__", "retained_occurrences", "after", n_after, n_before)
    add("__record__", "rejected_occurrences", "after", n_rejected, n_before)
    if not rejected.empty:
        for reason, count in rejected["reject_reason"].value_counts().sort_index().items():
            add("__record__", f"rejected_reason:{reason}", "after", int(count), n_before)
    add("__record__", ("reconciles_extracted_eq_retained_plus_rejected" if not extra_copies else
                       "reconciles_inputs_eq_copies_plus_retained_plus_rejected"), "after",
        int(n_before - extra_copies == n_after + n_rejected), n_before)
    if pre_extraction_rejected is not None:
        add("__record__", "pre_extraction_rejected_occurrences", "before", int(pre_extraction_rejected), None)
    return pd.DataFrame(out, columns=STATS_COLUMNS)


# ---------------------------------------------------------------- university matching


@dataclass(frozen=True)
class NameEntry:
    ror_id: str
    kind: str  # official | alias | acronym
    original: str
    norm: str


def _json_texts(value: Any) -> list[str]:
    """Names from ROR cells: plain text, JSON list of strings, or objects with 'value'."""
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return []
    try:
        obj: Any = json.loads(text)
    except json.JSONDecodeError:
        return [text.strip()]
    found: list[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, str):
            if x.strip():
                found.append(x.strip())
        elif isinstance(x, dict):
            walk(x.get("value"))
        elif isinstance(x, list):
            for item in x:
                walk(item)

    walk(obj)
    return list(dict.fromkeys(found))


def _clean_plain(value: Any) -> str | None:
    text = _raw_text(value)
    return None if text is None or text.strip() == "" else text.strip()


def build_ror_pool(candidates: pd.DataFrame, organizations: pd.DataFrame,
                   register: pd.DataFrame) -> tuple[dict[str, dict], list[NameEntry]]:
    """Candidate pool for matching.

    Acceptance is possible only for the M1 candidate list (ror_universities.csv)
    whose register status is 'accepted'. Register rows marked needs_review or
    excluded are kept as evidence: they can yield ambiguous or rejected outcomes
    but are never accepted. Organisations absent from the register are ignored.
    """
    cols = ["ror_id", "name_ar", "name_en", "aliases", "acronyms", "former_names", "country_code", "raw_ref"]
    require_columns(candidates, cols, "ror_universities")
    require_columns(organizations, cols, "ror_egyptian_organizations")
    require_columns(register, ["ror_id", "review_status", "review_reason"], "review register")
    for name, frame in (("candidates", candidates), ("register", register)):
        if frame["ror_id"].duplicated().any():
            raise ValueError(f"duplicate ror_id in {name}")
    status = {r["ror_id"]: (r["review_status"], r["review_reason"] or "") for r in register.to_dict("records")}
    candidate_ids = list(candidates["ror_id"])
    for rid in candidate_ids:
        if status.get(rid, ("", ""))[0] != "accepted":
            raise ValueError(f"candidate {rid} is not 'accepted' in the M1 review register")
    if (candidates["country_code"] != "EG").any():
        raise ValueError("candidate list contains non-EG organisations")
    rows = candidates.to_dict("records") + [
        r for r in organizations.to_dict("records") if r["ror_id"] not in set(candidate_ids)
    ]
    pool: dict[str, dict] = {}
    entries: list[NameEntry] = []
    cand_set = set(candidate_ids)
    for row in rows:
        rid = row["ror_id"]
        review_status, reason = status.get(rid, ("not_in_register", ""))
        in_candidates = rid in cand_set
        if not in_candidates and review_status not in REVIEW_STATUSES_KEPT_AS_EVIDENCE:
            continue
        pool[rid] = {
            "review_status": review_status, "review_reason": reason, "in_candidates": in_candidates,
            "name_en": _clean_plain(row["name_en"]), "name_ar": _clean_plain(row["name_ar"]),
            "raw_ref": row["raw_ref"],
        }
        for kind, texts in (
            ("official", [_clean_plain(row["name_en"]), _clean_plain(row["name_ar"])]),
            ("alias", _json_texts(row["aliases"]) + _json_texts(row["former_names"])),
            ("acronym", _json_texts(row["acronyms"])),
        ):
            for text in texts:
                if text is None:
                    continue
                norm = normalize_name(text)
                if norm:
                    entries.append(NameEntry(rid, kind, text, norm))
    return pool, entries


def _eligible_for_suggestion(pool: dict, rid: str) -> bool:
    info = pool[rid]
    return (info["in_candidates"] and info["review_status"] == "accepted") or \
        info["review_status"] == "needs_review"


def _display_name(pool: dict, rid: str) -> str:
    info = pool[rid]
    return info["name_en"] or info["name_ar"] or ""


def _resolve_hits(ids: list[str], pool: dict, method: str, notes_prefix: str) -> dict:
    if len(ids) > 1:
        return {"status": "ambiguous", "method": method, "ror_id": None, "score": None, "margin": None,
                "notes": f"{notes_prefix}: {len(ids)} distinct ROR IDs match ({', '.join(ids)}); "
                         "no automatic choice.", "reason": "multiple_candidates", "suggested_ror_id": None}
    rid = ids[0]
    info = pool[rid]
    base = {"method": method, "score": 100.0, "margin": None, "suggested_ror_id": rid}
    if info["in_candidates"] and info["review_status"] == "accepted":
        return {**base, "status": "accepted", "ror_id": rid, "reason": "accepted",
                "notes": f"{notes_prefix}: M1-accepted candidate {rid}."}
    if info["review_status"] == "excluded":
        return {**base, "status": "rejected", "ror_id": None, "reason": "excluded_by_m1_scope",
                "notes": f"{notes_prefix}: {rid} excluded by M1 scope review ({info['review_reason']})."}
    return {**base, "status": "ambiguous", "ror_id": None, "reason": "not_accepted_by_m1",
            "notes": f"{notes_prefix}: {rid} is '{info['review_status']}' in M1 register "
                     f"({info['review_reason']}); M4 cannot accept it."}


def _rank_candidates(norm: str, entries: list[NameEntry], pool: dict) -> list[dict]:
    """Best similarity per ROR ID (university level, not per alias). Ties ordered by ror_id for display only."""
    best: dict[str, tuple[float, NameEntry]] = {}
    for e in entries:
        score = float(fuzz.ratio(norm, e.norm))
        if e.ror_id not in best or score > best[e.ror_id][0]:
            best[e.ror_id] = (score, e)
    ranked = [{"ror_id": rid, "score": s, "entry": e} for rid, (s, e) in best.items()]
    ranked.sort(key=lambda x: (-x["score"], x["ror_id"]))
    return ranked


def _auto_match(name: str | None, norm: str | None, by_norm: dict[str, list[NameEntry]],
                entries: list[NameEntry], pool: dict, threshold: float, margin_min: float) -> dict:
    if norm is None:
        return {"status": "rejected", "method": "unmatched", "ror_id": None, "score": None, "margin": None,
                "notes": "Wikipedia row has no usable name; rejected occurrence.", "reason": "missing_name",
                "suggested_ror_id": None, "ranked": []}
    hits_stages = [
        ("exact", "exact", lambda e: e.kind == "official" and e.original.strip() == name.strip()),
        ("normalized_exact", "normalized_exact", lambda e: e.kind == "official"),
        ("alias_acronym", None, lambda e: e.kind in ("alias", "acronym")),
    ]
    for stage_name, method, pred in hits_stages:
        hits = [e for e in by_norm.get(norm, []) if pred(e)]
        if hits:
            chosen = method or ("acronym" if all(e.kind == "acronym" for e in hits) else "alias")
            ids = sorted({e.ror_id for e in hits})
            result = _resolve_hits(ids, pool, chosen, f"{chosen} match on {hits[0].original!r}")
            result["ranked"] = []
            return result
    # Fuzzy stage: suggestions only, computed over eligible names and kept for review.
    ranked_all = _rank_candidates(norm, entries, pool)
    eligible = [c for c in ranked_all if _eligible_for_suggestion(pool, c["ror_id"])]
    if not eligible:
        return {"status": "unmatched", "method": "unmatched", "ror_id": None, "score": None, "margin": None,
                "notes": "No exact, alias or acronym match; no eligible candidate.", "reason": "no_candidate",
                "suggested_ror_id": None, "ranked": ranked_all, "fuzzy_top": None}
    top = eligible[0]
    runner = eligible[1]["score"] if len(eligible) > 1 else 0.0
    margin = round(top["score"] - runner, 2)
    fuzzy_top = {"score": top["score"], "margin": margin}
    if top["score"] >= threshold:
        tie_note = " Tie between distinct ROR IDs; no automatic preference." if (
            len(eligible) > 1 and eligible[1]["score"] == top["score"]) else ""
        close_note = " Runner-up is close; compare both candidates manually." if margin < margin_min else ""
        notes = (f"Fuzzy suggestion only; manual confirmation required. Suggested {top['ror_id']} via "
                 f"{top['entry'].original!r} ({top['entry'].kind}); RapidFuzz ratio {top['score']:.2f} "
                 f"(threshold {threshold:g}); margin {margin:.2f} (minimum {margin_min:g}).{tie_note}{close_note}")
        return {"status": "ambiguous", "method": "fuzzy", "ror_id": None, "score": round(top["score"], 2),
                "margin": margin, "notes": notes, "reason": "fuzzy_suggestion",
                "suggested_ror_id": top["ror_id"], "ranked": ranked_all, "fuzzy_top": fuzzy_top}
    return {"status": "unmatched", "method": "unmatched", "ror_id": None, "score": None, "margin": None,
            "notes": (f"No exact, alias or acronym match; closest eligible name {top['entry'].original!r} "
                      f"({top['ror_id']}) scores {top['score']:.2f}, below threshold {threshold:g}."),
            "reason": "below_threshold", "suggested_ror_id": None, "ranked": ranked_all, "fuzzy_top": fuzzy_top}


def occurrence_identity(raw_ref: Any) -> str:
    """Occurrence identity = canonical file + locator, with no source_id metadata."""
    ref, status = parse_raw_ref(raw_ref)
    if status != "valid":
        raise ValueError("raw_ref is not a valid occurrence identity")
    obj = strict_json_loads(ref)
    return _canonical_file_locator(obj["file"], obj["locator"])


def _load_decisions(decisions: pd.DataFrame | None, wiki_refs: set[str], pool: dict) -> dict[str, dict]:
    """Reviewed human decisions keyed by occurrence raw_ref. Stale or unsafe rows raise."""
    if decisions is None or decisions.empty:
        return {}
    require_columns(decisions, DECISION_COLUMNS, "match decisions")
    out: dict[str, dict] = {}
    for row in decisions.where(decisions.notna(), None).to_dict("records"):
        ref, _ = parse_raw_ref(row["raw_ref"])
        ident = occurrence_identity(row["raw_ref"]) if ref is not None else None
        if ident is None or ident not in wiki_refs:
            raise ValueError(f"decision refers to an unknown Wikipedia occurrence: {row['raw_ref']!r}")
        if ident in out:
            raise ValueError(f"duplicate decision for occurrence {ident}")
        decision = (row["decision"] or "").strip()
        if decision not in {"accepted", "rejected"}:
            raise ValueError(f"decision must be accepted or rejected, got {decision!r}")
        reviewed_on = (row["reviewed_on"] or "").strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", reviewed_on):
            raise ValueError(f"reviewed_on must be YYYY-MM-DD for {ref}")
        try:
            datetime.date.fromisoformat(reviewed_on)
        except ValueError as exc:
            raise ValueError(f"reviewed_on is not a real calendar date for {ref}: {reviewed_on!r}") from exc
        if not (row["reviewer"] or "").strip() or not (row["reason"] or "").strip():
            raise ValueError(f"reviewer and reason are required for {ref}")
        rid = (row["ror_id"] or "").strip() or None
        if decision == "accepted":
            if rid is None or rid not in pool or not _eligible_for_acceptance(pool, rid):
                raise ValueError(f"accepted decision needs an M1-accepted candidate ROR ID: {rid!r}")
        elif rid is not None:
            raise ValueError("rejected decision must leave ror_id empty")
        out[ident] = {"decision": decision, "ror_id": rid, "reviewer": row["reviewer"].strip(),
                    "reviewed_on": reviewed_on, "reason": row["reason"].strip()}
    return out


def _eligible_for_acceptance(pool: dict, rid: str) -> bool:
    info = pool[rid]
    return info["in_candidates"] and info["review_status"] == "accepted"


def parse_year(value: Any) -> tuple[int | None, str]:
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return None, "missing"
    text = text.strip()
    if re.fullmatch(r"[0-9]{4}", text) and 1800 <= int(text) <= 2100:
        return int(text), "valid"
    return None, "invalid"


def parse_group(value: Any) -> tuple[str, str]:
    text = _raw_text(value)
    if text is None or text.strip() == "":
        return "Unknown", "missing"
    text = text.strip()
    return (text, "valid") if text in UNIVERSITY_GROUPS else ("Unknown", "invalid")


@dataclass
class UniversityMatchResult:
    matching: pd.DataFrame
    audit: pd.DataFrame
    candidates_report: pd.DataFrame
    rejected: pd.DataFrame
    events: list[dict]
    wiki_meta: dict[str, dict]
    fuzzy_tops: list[tuple[float, float]] = field(default_factory=list)


def match_universities(wiki: pd.DataFrame, candidates: pd.DataFrame, organizations: pd.DataFrame,
                       register: pd.DataFrame, decisions: pd.DataFrame | None = None, *,
                       fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
                       fuzzy_margin: float = DEFAULT_FUZZY_MARGIN, top_k: int = 3) -> UniversityMatchResult:
    """Match each Wikipedia occurrence in fixed stage order.

    exact -> normalized_exact -> alias/acronym -> fuzzy (suggestion only) ->
    manual decision (overrides automatic result, keeps automatic evidence) -> unmatched.
    """
    require_columns(wiki, ["name", "founding_year", "group", "source_url", "raw_ref"], "wikipedia_universities")
    pool, entries = build_ror_pool(candidates, organizations, register)
    by_norm: dict[str, list[NameEntry]] = {}
    for e in entries:
        by_norm.setdefault(e.norm, []).append(e)
    grouped_wiki: dict[str, list[tuple[dict, str]]] = {}
    for pos, row in enumerate(wiki.to_dict("records")):
        ref, status = parse_raw_ref(row["raw_ref"])
        if status != "valid":
            raise ValueError(f"wikipedia row {pos + 2}: raw_ref must be a file+locator object")
        ident = occurrence_identity(row["raw_ref"])
        grouped_wiki.setdefault(ident, []).append((row, ref))

    unique_wiki: list[tuple[dict, str, str]] = []
    wiki_rejected: list[dict] = []
    wiki_dedup_events: list[dict] = []
    refs_seen: set[str] = set()
    for ident, copies in grouped_wiki.items():
        # raw_ref metadata (optional source_id) is not part of occurrence identity.
        signatures = {
            canonical_json({k: _raw_text(v) for k, v in row.items() if k != "raw_ref"})
            for row, _ in copies
        }
        if len(signatures) > 1:
            raise ValueError(f"incompatible Wikipedia copies at physical occurrence {ident}")
        copies.sort(key=lambda pair: pair[1])
        row, ref = copies[0]
        unique_wiki.append((row, ref, ident))
        refs_seen.add(ident)
        for duplicate_row, duplicate_ref in copies[1:]:
            wiki_dedup_events.append(_uni_event(
                ref, _raw_text(row.get("name")), "dedup_occurrence", "__record__",
                duplicate_ref, ref, "identical Wikipedia occurrence copy collapsed"))

    decisions_by_ref = _load_decisions(decisions, refs_seen, pool)

    matching_rows, audit_rows, cand_rows = [], [], []
    rejected_rows = wiki_rejected
    events = wiki_dedup_events
    wiki_meta: dict[str, dict] = {}
    fuzzy_tops: list[tuple[float, float]] = []
    for row, ref, ident in unique_wiki:
        name = _raw_text(row["name"])
        norm = normalize_name(name)
        auto = _auto_match(name, norm, by_norm, entries, pool, fuzzy_threshold, fuzzy_margin)
        if auto.get("fuzzy_top"):
            fuzzy_tops.append((auto["fuzzy_top"]["score"], auto["fuzzy_top"]["margin"]))
        final = dict(auto)
        review_decision = None
        decision = decisions_by_ref.get(ident)
        if decision is not None:
            final.update({
                "status": "accepted" if decision["decision"] == "accepted" else "rejected",
                "method": "manual", "ror_id": decision["ror_id"] if decision["decision"] == "accepted" else None,
                "score": None, "margin": None, "reason": "manual_decision",
                "review_decision": decision["decision"],
                "notes": (f"Manual decision by {decision['reviewer'] or 'unknown'} on {decision['reviewed_on']}: "
                          f"{decision['reason']}. Automatic result was {auto['status']}/{auto['method']}."),
            })
            review_decision = decision["decision"]
        if final["status"] == "accepted" and final["method"] != "manual":
            final["notes"] = final["notes"] or ""
        wiki_meta[ref] = {"founding_year": None, "group": "Unknown"}
        year, year_status = parse_year(row["founding_year"])
        group, group_status = parse_group(row["group"])
        wiki_meta[ref]["founding_year"] = year
        wiki_meta[ref]["group"] = group
        if year_status == "invalid":
            events.append(_uni_event(ref, name, "university_metadata", "founding_year", row["founding_year"],
                                     None, "invalid founding_year set to null"))
        if group_status == "invalid":
            events.append(_uni_event(ref, name, "university_metadata", "university_group", row["group"],
                                     "Unknown", "group not in Public/Private/National/Unknown; set to Unknown"))

        score = None if final["score"] is None else round(float(final["score"]), 2)
        margin = None if final["margin"] is None else round(float(final["margin"]), 2)
        matching_rows.append({
            "name": name, "normalized_name": norm, "ror_id": final["ror_id"],
            "match_method": final["method"], "score": score, "status": final["status"],
            "review_notes": final["notes"], "raw_ref": ref, "score_margin": margin,
            "review_decision": review_decision,
        })
        matched_name = None
        if final["ror_id"]:
            matched_name = _display_name(pool, final["ror_id"])
        audit_rows.append({
            **matching_rows[-1],
            "matched_ror_name": matched_name, "suggested_ror_id": final.get("suggested_ror_id"),
            "pool_status": pool[final["suggested_ror_id"]]["review_status"] if final.get("suggested_ror_id") else None,
            "reason_code": final.get("reason"),
            "fuzzy_top_score": round(auto["fuzzy_top"]["score"], 2) if auto.get("fuzzy_top") else None,
            "fuzzy_margin": round(auto["fuzzy_top"]["margin"], 2) if auto.get("fuzzy_top") else None,
            "wiki_founding_year_raw": row["founding_year"], "wiki_group_raw": row["group"],
            "source_url": row["source_url"],
        })
        if final["status"] == "accepted":
            events.append(_uni_event(ref, name, "university_matching", "ror_id", None, final["ror_id"],
                                     f"accepted {final['method']} match"))
        if final["status"] == "rejected":
            rejected_rows.append({
                "source": "wikipedia", "record_id": name or "", "raw_ref": ref,
                "step": "university_matching", "reject_reason": final.get("reason") or "rejected",
                "record_payload": canonical_json({k: v for k, v in row.items() if _raw_text(v) is not None}),
            })
            events.append(_uni_event(ref, name, "university_matching", "__record__", ref, None,
                                     f"rejected: {final.get('reason')}"))
        if final["status"] in ("ambiguous", "unmatched") and final.get("ranked") is not None:
            for rank, cand in enumerate(final.get("ranked", [])[:top_k], start=1):
                info = pool[cand["ror_id"]]
                cand_rows.append({
                    "raw_ref": ref, "name": name, "rank": rank, "ror_id": cand["ror_id"],
                    "candidate_name": _display_name(pool, cand["ror_id"]),
                    "matched_text": cand["entry"].original, "matched_via": cand["entry"].kind,
                    "similarity": round(cand["score"], 2), "pool_status": info["review_status"],
                    "in_m1_candidate_list": info["in_candidates"],
                })

    matching = pd.DataFrame(matching_rows, columns=MATCH_COLUMNS)
    audit = pd.DataFrame(audit_rows)
    return UniversityMatchResult(
        matching=matching, audit=audit,
        candidates_report=pd.DataFrame(cand_rows, columns=[
            "raw_ref", "name", "rank", "ror_id", "candidate_name", "matched_text", "matched_via",
            "similarity", "pool_status", "in_m1_candidate_list"]),
        rejected=pd.DataFrame(rejected_rows, columns=REJECT_COLUMNS),
        events=events, wiki_meta=wiki_meta, fuzzy_tops=fuzzy_tops,
    )


def _uni_event(ref: str, name: str | None, step: str, column: str, before: Any, after: Any, reason: str) -> dict:
    return {"step": step, "column": column, "source": "wikipedia", "source_id": None, "raw_ref": ref,
            "before_value": before, "after_value": after, "reason": reason,
            "survivor_source_id": None, "survivor_raw_ref": None}


def fuzzy_sensitivity(fuzzy_tops: list[tuple[float, float]],
                      thresholds: Iterable[float] = (80, 85, 90, 95),
                      margins: Iterable[float] = (0, 3, 5, 10)) -> pd.DataFrame:
    """How many rows would become suggestions under other threshold/margin choices.

    Input: (top score, margin) for every occurrence that reached the fuzzy stage.
    Use it to test the provisional 90/5 values before the team adopts them.
    """
    rows = []
    for t in thresholds:
        above = [m for s, m in fuzzy_tops if s >= t]
        for m_min in margins:
            rows.append({
                "threshold": t, "minimum_margin": m_min,
                "suggestions_at_threshold": len(above),
                "suggestions_with_margin_ok": sum(1 for m in above if m >= m_min),
                "suggestions_flagged_close": sum(1 for m in above if m < m_min),
                "rows_reaching_fuzzy_stage": len(fuzzy_tops),
            })
    return pd.DataFrame(rows, columns=["threshold", "minimum_margin", "suggestions_at_threshold",
                                       "suggestions_with_margin_ok", "suggestions_flagged_close",
                                       "rows_reaching_fuzzy_stage"])


def build_cleaned_universities(candidates: pd.DataFrame, matching: pd.DataFrame,
                               wiki_meta: Mapping[str, dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per M1-accepted candidate. Wikipedia metadata comes only from accepted matches.

    Conflicting founding years or groups across several Wikipedia rows for the same
    ROR ID are not picked silently: the year becomes null, the group Unknown, and the
    conflict is written to the conflicts table for review.
    """
    accepted = matching[matching.status.eq("accepted")]
    by_ror: dict[str, list[dict]] = {}
    for row in accepted.to_dict("records"):
        by_ror.setdefault(row["ror_id"], []).append(row)
    rows, conflicts = [], []
    for cand in candidates.to_dict("records"):
        rid = cand["ror_id"]
        wiki_rows = by_ror.get(rid, [])
        years = sorted({wiki_meta[w["raw_ref"]]["founding_year"] for w in wiki_rows
                        if wiki_meta[w["raw_ref"]]["founding_year"] is not None})
        groups = sorted({wiki_meta[w["raw_ref"]]["group"] for w in wiki_rows} - {"Unknown"})
        wiki_refs = [w["raw_ref"] for w in wiki_rows]
        year: int | None = None
        if len(years) == 1:
            year = years[0]
        elif len(years) > 1:
            conflicts.append({"source": "wikipedia", "group_key": f"ror_id={rid}", "conflict_type": "founding_year",
                              "raw_refs": canonical_json(wiki_refs), "values": canonical_json(years),
                              "decision_status": "pending_review; founding_year set to null"})
        group = "Unknown"
        if len(groups) == 1:
            group = groups[0]
        elif len(groups) > 1:
            conflicts.append({"source": "wikipedia", "group_key": f"ror_id={rid}", "conflict_type": "university_group",
                              "raw_refs": canonical_json(wiki_refs), "values": canonical_json(groups),
                              "decision_status": "pending_review; university_group set to Unknown"})
        evidence = [json.loads(cand["raw_ref"])] + [json.loads(r) for r in wiki_refs]
        rows.append({
            "university_id": rid, "ror_id": rid,
            "name_ar": _clean_plain(cand["name_ar"]), "name_en": _clean_plain(cand["name_en"]),
            "founding_year": year, "university_group": group,
            "country_code": _clean_plain(cand["country_code"]) or "EG",
            "raw_ref": canonical_json(evidence),
        })
    cleaned = pd.DataFrame(rows, columns=UNIVERSITY_COLUMNS)
    cleaned["founding_year"] = pd.array(
        [None if pd.isna(v) else int(v) for v in cleaned["founding_year"].tolist()], dtype="Int64")
    validate_universities(cleaned)
    return cleaned, pd.DataFrame(conflicts, columns=CONFLICT_COLUMNS)


def validate_universities(cleaned: pd.DataFrame) -> None:
    problems = []
    if list(cleaned.columns) != UNIVERSITY_COLUMNS:
        problems.append("columns differ from contract")
    if cleaned["university_id"].duplicated().any():
        problems.append("university_id not unique")
    if (cleaned["university_id"] != cleaned["ror_id"]).any():
        problems.append("university_id must equal ror_id")
    if (~cleaned["university_group"].isin(UNIVERSITY_GROUPS)).any():
        problems.append("university_group outside allowed values")
    if (cleaned["country_code"] != "EG").any():
        problems.append("country_code must be EG")
    if problems:
        raise ValueError(f"cleaned universities failed validation: {problems}")


def validate_matching(matching: pd.DataFrame) -> None:
    problems = []
    if list(matching.columns) != MATCH_COLUMNS:
        problems.append("columns differ from contract")
    if matching["raw_ref"].duplicated().any():
        problems.append("raw_ref must be unique per Wikipedia occurrence")
    accepted = matching[matching.status.eq("accepted")]
    if accepted["ror_id"].isna().any():
        problems.append("accepted rows need ror_id")
    if (~matching.status.isin(MATCH_STATUSES)).any():
        problems.append("unknown status")
    if (~matching.match_method.isin(MATCH_METHODS)).any():
        problems.append("unknown match_method")
    non_accepted = matching[~matching.status.eq("accepted")]
    if non_accepted["ror_id"].notna().any():
        problems.append("ror_id must be empty unless accepted (suggestions live in review_notes/audit)")
    if problems:
        raise ValueError(f"university matching failed validation: {problems}")


def count_status(matching: pd.DataFrame) -> dict[str, int]:
    return {s: int(matching.status.eq(s).sum()) for s in MATCH_STATUSES}
