"""Canonical raw_ref contract (M3-001).

Draft shared contract. When M1's serializer is merged, replace the body of
``canonical_raw_ref`` with an import from M1 instead of keeping two production
serializers. The contract is: compact JSON object with exactly the keys
``file`` (project-relative, forward slashes) and ``locator``.
"""
from __future__ import annotations

import json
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
    if "\\" in file or file.startswith("/"):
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


def parse_raw_ref(value: str) -> tuple[str, str]:
    """Return (file, locator) from a canonical raw_ref cell; validates strictly."""
    if not isinstance(value, str):
        raise RawRefError("raw_ref must be a JSON string")
    obj = strict_json_loads(value)
    if not isinstance(obj, dict) or set(obj) != {"file", "locator"}:
        raise RawRefError("raw_ref must be an object with exactly file and locator")
    canonical_raw_ref(obj["file"], obj["locator"])  # validates types/paths
    return obj["file"], obj["locator"]
