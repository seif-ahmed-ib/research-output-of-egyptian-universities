"""Abstract reconstruction, selection and mapping validation (Member 3).

Inputs: M2 extracts (openalex_works.csv / crossref_works.csv) with
source, source_id, abstract_inverted_index, raw_ref. Source extracts are never
modified. Decoding is strict: duplicate JSON keys, NaN and malformed JSON are
invalid, not silently repaired.
"""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Optional, Sequence

import pandas as pd

from src.raw_ref import occurrence_key, strict_json_loads
from src.text_processing import is_missing

logger = logging.getLogger("abstract_rebuilder")

COMPLETE = "complete"
PARTIAL = "partial"
MISSING = "missing"
INVALID = "invalid"
USABLE_STATUSES = {COMPLETE: 2, PARTIAL: 1}
RECONSTRUCTED_COLUMNS = ["source", "source_id", "abstract", "status", "raw_ref"]


class AbstractRebuildError(ValueError):
    """Structural problem with a handoff table (duplicates, orphans, conflicts)."""


def _valid_position(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def rebuild_abstract(index: Any) -> tuple[Optional[str], str, str]:
    """Rebuild text from an OpenAlex-style inverted index.

    Returns (text_or_None, status, reason). Positions are sorted, never used as
    list indices, so huge sparse positions are safe.
    """
    if index is None:
        return None, MISSING, "absent"
    if isinstance(index, str):
        if not index.strip():
            return None, MISSING, "empty_cell"
        try:
            index = strict_json_loads(index)
        except ValueError:
            return None, INVALID, "malformed_json"
        if index is None:
            return None, MISSING, "json_null"
    if not isinstance(index, dict):
        return None, INVALID, "not_a_mapping"
    if not index:
        return None, MISSING, "empty_mapping"

    pairs: list[tuple[int, str]] = []
    for word, positions in index.items():
        if not isinstance(word, str) or not word.strip():
            return None, INVALID, "blank_token"
        if not isinstance(positions, list) or not positions:
            return None, INVALID, "positions_not_nonempty_list"
        if not all(_valid_position(p) for p in positions):
            return None, INVALID, "invalid_position"
        if len(set(positions)) != len(positions):
            return None, INVALID, "repeated_position_for_word"
        pairs.extend((p, word) for p in positions)

    pairs.sort()
    for previous, current in zip(pairs, pairs[1:]):
        if previous[0] == current[0]:
            return None, INVALID, "conflicting_words_at_position"

    words = [word for _, word in pairs]
    complete = all(position == offset for offset, (position, _) in enumerate(pairs))
    return " ".join(words), (COMPLETE if complete else PARTIAL), "ok"


def _read_text_cell(value) -> Any:
    return None if is_missing(value) else value


def reconstruct_abstracts(extracts: pd.DataFrame) -> pd.DataFrame:
    """One reconstructed attempt per input occurrence, keyed by canonical raw_ref."""
    required = {"source", "source_id", "abstract_inverted_index", "raw_ref"}
    missing = required - set(extracts.columns)
    if missing:
        raise AbstractRebuildError(f"extracts missing columns: {sorted(missing)}")

    identities = [
        _occurrence_key(record.raw_ref, record.source_id)
        for record in extracts.itertuples(index=False)
    ]
    if len(set(identities)) != len(identities):
        raise AbstractRebuildError("duplicate occurrence identity (file + locator)")

    rows, reasons = [], Counter()
    for (_, record), identity in zip(extracts.iterrows(), identities):
        text, status, reason = rebuild_abstract(_read_text_cell(record["abstract_inverted_index"]))
        reasons[f"{status}:{reason}"] += 1
        rows.append({
            "source": record["source"],
            "source_id": _read_text_cell(record["source_id"]),
            "abstract": text,
            "status": status,
            "raw_ref": identity,
        })
    logger.info("Abstract reconstruction reasons: %s", dict(reasons))
    return pd.DataFrame(rows, columns=RECONSTRUCTED_COLUMNS)


def select_abstract(candidates: Sequence[dict], source_priority: Optional[Sequence[str]] = None) -> dict:
    """Choose one abstract for one work.

    candidates: dicts with raw_ref, status, abstract, source.
    Complete beats partial; missing/invalid never contribute text. Ties on rank
    are broken by configured source priority, then by canonical raw_ref
    (fallback, fixture use only). Conflicting texts among the top rank are
    reported and all contributors are preserved.
    """
    eligible = [c for c in candidates
                if c.get("status") in USABLE_STATUSES and not is_missing(c.get("abstract"))]
    if not eligible:
        return {"abstract": None, "status": None, "selected_raw_ref": None,
                "conflict": False, "fallback_used": False, "eligible_count": 0}

    best_rank = max(USABLE_STATUSES[c["status"]] for c in eligible)
    top = [c for c in eligible if USABLE_STATUSES[c["status"]] == best_rank]

    def priority(candidate: dict) -> int:
        if not source_priority:
            return 0
        if candidate["source"] in source_priority:
            return list(source_priority).index(candidate["source"])
        return len(source_priority)

    top_sorted = sorted(top, key=lambda c: (priority(c), c["raw_ref"]))
    chosen = top_sorted[0]
    priorities = [priority(c) for c in top]
    fallback = (not source_priority) or len(set(priorities)) < len(priorities)
    texts = {c["abstract"] for c in top}
    return {
        "abstract": chosen["abstract"],
        "status": chosen["status"],
        "selected_raw_ref": chosen["raw_ref"],
        "conflict": len(texts) > 1,
        "fallback_used": fallback,
        "eligible_count": len(eligible),
    }


def _nonblank(value, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AbstractRebuildError(f"{label} must be a non-blank string")
    return value


def _occurrence_key(value: Any, source_id: Any) -> str:
    try:
        return occurrence_key(value, source_id=_read_text_cell(source_id))
    except ValueError as exc:
        raise AbstractRebuildError(str(exc)) from exc


def expand_mapping(mapping: pd.DataFrame, extracts: pd.DataFrame, *,
                   allow_missing_occurrences: bool = False) -> pd.DataFrame:
    """Expand M2 source_work_mapping rows into occurrence-level rows.

    mapping: source, source_id, work_id, raw_ref (JSON array of {file, locator}).
    Rejects: duplicate logical keys, empty arrays, duplicate contributors,
    contributors that appear in two mapping rows, occurrences assigned to two
    works, source/source_id contradictions with the extract, and (by default)
    contributors absent from the extracts.
    """
    for frame, name, cols in ((mapping, "mapping", {"source", "source_id", "work_id", "raw_ref"}),
                              (extracts, "extracts", {"source", "source_id", "raw_ref"})):
        missing = cols - set(frame.columns)
        if missing:
            raise AbstractRebuildError(f"{name} missing columns: {sorted(missing)}")

    seen_keys: set[tuple[str, str]] = set()
    expanded = []
    for record in mapping.itertuples(index=False):
        source = _nonblank(record.source, "mapping.source")
        source_id = _nonblank(record.source_id, "mapping.source_id")
        work_id = _nonblank(record.work_id, "mapping.work_id")
        key = (source, source_id)
        if key in seen_keys:
            raise AbstractRebuildError(f"duplicate logical mapping key {key}")
        seen_keys.add(key)
        try:
            contributors = strict_json_loads(record.raw_ref)
        except ValueError as exc:
            raise AbstractRebuildError(f"mapping raw_ref is not valid JSON: {exc}") from exc
        if not isinstance(contributors, list) or not contributors:
            raise AbstractRebuildError(f"mapping raw_ref must be a non-empty array for {key}")
        local = set()
        for obj in contributors:
            if not isinstance(obj, dict):
                raise AbstractRebuildError("contributor must be an object with file and locator")
            identity = _occurrence_key(obj, source_id)
            if identity in local:
                raise AbstractRebuildError(f"duplicate contributor inside one array for {key}")
            local.add(identity)
            expanded.append({"raw_ref": identity, "source": source,
                             "source_id": source_id, "work_id": work_id})

    occurrences = pd.DataFrame(expanded, columns=["raw_ref", "source", "source_id", "work_id"])
    if occurrences["raw_ref"].duplicated().any():
        raise AbstractRebuildError("an occurrence is listed under more than one mapping key")

    extract_identities: dict[str, tuple[str, Any]] = {}
    for record in extracts.itertuples(index=False):
        identity = _occurrence_key(record.raw_ref, record.source_id)
        if identity in extract_identities:
            raise AbstractRebuildError("duplicate occurrence identity in extracts")
        extract_identities[identity] = (record.source, record.source_id)

    absent = [rid for rid in occurrences["raw_ref"] if rid not in extract_identities]
    if absent and not allow_missing_occurrences:
        raise AbstractRebuildError(f"{len(absent)} mapped occurrence(s) absent from extracts")
    keep = []
    for record in occurrences.itertuples(index=False):
        if record.raw_ref not in extract_identities:
            logger.warning("Mapped occurrence absent from extracts (reported, not used): %s", record.raw_ref)
            continue
        ext_source, ext_source_id = extract_identities[record.raw_ref]
        if ext_source != record.source:
            raise AbstractRebuildError("source contradicts extract for " + record.raw_ref)
        if not is_missing(ext_source_id) and str(ext_source_id) != record.source_id:
            raise AbstractRebuildError("source_id contradicts extract for " + record.raw_ref)
        keep.append(record._asdict())
    return pd.DataFrame(keep, columns=["raw_ref", "source", "source_id", "work_id"])


def build_work_abstracts(expanded: pd.DataFrame, reconstructed: pd.DataFrame,
                         source_priority: Optional[Sequence[str]] = None) -> pd.DataFrame:
    """One selected abstract per work, using only contributors of that work."""
    by_identity = {}
    for row in reconstructed.itertuples(index=False):
        key = _occurrence_key(row.raw_ref, getattr(row, "source_id", None))
        if key in by_identity:
            raise AbstractRebuildError("duplicate occurrence identity in reconstructed abstracts")
        by_identity[key] = row
    rows = []
    for work_id, group in expanded.groupby("work_id", sort=True):
        candidates = []
        for occ in group.itertuples(index=False):
            key = _occurrence_key(occ.raw_ref, getattr(occ, "source_id", None))
            recon = by_identity.get(key)
            if recon is None:
                continue
            candidates.append({"raw_ref": key, "source": occ.source,
                               "status": recon.status, "abstract": recon.abstract})
        chosen = select_abstract(candidates, source_priority)
        rows.append({"work_id": work_id, **chosen, "contributors": len(group)})
    return pd.DataFrame(rows, columns=["work_id", "abstract", "status", "selected_raw_ref",
                                       "conflict", "fallback_used", "eligible_count", "contributors"])


def validate_work_university(links: pd.DataFrame, eligible_works: Optional[set] = None,
                             cleaned_universities: Optional[set] = None) -> pd.DataFrame:
    """Check work_university links from M5. Orphan checks run when parents are supplied."""
    for column in ("work_id", "university_id"):
        if column not in links.columns:
            raise AbstractRebuildError(f"links missing column {column}")
        for value in links[column]:
            _nonblank(value, column)
    if links.duplicated(subset=["work_id", "university_id"]).any():
        raise AbstractRebuildError("duplicate (work_id, university_id) link")
    if eligible_works is not None and not set(links["work_id"]) <= eligible_works:
        raise AbstractRebuildError("link references a work that is not eligible")
    if cleaned_universities is not None and not set(links["university_id"]) <= cleaned_universities:
        raise AbstractRebuildError("link references an unknown university")
    return links
