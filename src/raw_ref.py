"""Canonical raw_ref contract (M3-001).

Draft shared contract. When M1's serializer is merged, replace the body of
``canonical_raw_ref`` with an import from M1 instead of keeping two production
serializers. Identity uses only ``file`` (project-relative, forward slashes)
and ``locator``. Producers may also provide optional ``source_id`` metadata.
"""
from __future__ import annotations

import json
from pathlib import PureWindowsPath
from typing import Any


class RawRefError(ValueError):
    """Raised for malformed or non-canonical raw references."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict:
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise RawRefError(f"duplicate JSON object key {key!r}")
        obj[key] = value
    return obj


def _reject_constant(name: str) -> None:
    raise RawRefError(f"non-standard JSON constant {name}")


def strict_json_loads(text: str) -> Any:
    """JSON decoding that rejects duplicate keys and NaN/Infinity literals.

    Limitation (documented in the handoff): this guards the decoding boundary
    only; a typed mapping built elsewhere cannot be checked for duplicates.
    """
    return json.loads(
        text,
        object_pairs_hook=_reject_duplicate_keys,
        parse_constant=_reject_constant,
    )


def canonical_raw_ref(file: str, locator: str) -> str:
    """Serialize (file, locator) as the canonical compact JSON cell."""
    if not isinstance(file, str) or not file.strip():
        raise RawRefError("file must be a non-blank string")
    if "\\" in file or file.startswith("/") or PureWindowsPath(file).drive or "\x00" in file:
        raise RawRefError("file must be project-relative with forward slashes")
    if any(part in ("", ".", "..") for part in file.split("/")):
        raise RawRefError(f"file has empty or relative segments: {file!r}")
    if not isinstance(locator, str) or not locator.strip():
        raise RawRefError("locator must be a non-blank string")
    return json.dumps(
        {"file": file, "locator": locator},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def _validated_identity(obj: Any) -> tuple[str, str]:
    if not isinstance(obj, dict) or not {"file", "locator"} <= obj.keys() or obj.keys() - {
        "file", "locator", "source_id"
    }:
        raise RawRefError("raw_ref must have file and locator and may include source_id")
    canonical_raw_ref(obj["file"], obj["locator"])
    source_id = obj.get("source_id")
    if source_id is not None and (not isinstance(source_id, str) or not source_id.strip()):
        raise RawRefError("raw_ref source_id must be a non-blank string or null")
    return obj["file"], obj["locator"]


def parse_raw_ref(value: str) -> tuple[str, str]:
    """Return the validated occurrence identity (file, locator)."""
    if not isinstance(value, str):
        raise RawRefError("raw_ref must be a JSON string")
    return _validated_identity(strict_json_loads(value))


def occurrence_key(value: Any, *, source_id: str | None) -> str:
    """Canonicalize a JSON cell or contributor object against its enclosing source ID."""
    if isinstance(value, str):
        value = strict_json_loads(value)
    file, locator = _validated_identity(value)
    metadata_id = value.get("source_id")
    if metadata_id is not None and metadata_id != source_id:
        raise RawRefError("raw_ref source_id contradicts the enclosing source_id")
    return canonical_raw_ref(file, locator)
