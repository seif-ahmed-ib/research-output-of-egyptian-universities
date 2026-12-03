"""File utilities for Project 23 Phase 1."""

from pathlib import Path, PureWindowsPath
import hashlib
import json
import re
from urllib.parse import urlsplit
import csv
import os
import tempfile
from datetime import datetime, timezone

MANIFEST_COLUMNS = ("file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes")


def canonical_project_path(path, project_root=None, allowed_subdir=None):
    """Project-relative POSIX path; reject traversal and outside-root files.

    Supply project_root for a strict shared contract. Without it, the repository
    working directory is used; tests outside the repository can explicitly set
    their tmp_path as root. Windows path strings are supported on Windows hosts.
    """
    raw = str(path)
    normalized = raw.replace("\\", "/")
    if not normalized or normalized in (".", ".."):
        raise ValueError("Invalid raw path")
    windows_path = PureWindowsPath(raw)
    if windows_path.drive and not windows_path.root:
        raise ValueError("Drive-relative raw paths are not allowed")
    if ".." in normalized.split("/"):
        raise ValueError("Raw path traversal is not allowed")
    # A Windows drive/path is not silently converted into a relative POSIX one.
    if os.name != "nt" and windows_path.drive:
        raise ValueError("Windows absolute path requires a Windows host")
    root = Path(project_root or Path.cwd()).resolve()
    candidate = Path(normalized)
    target = (candidate if candidate.is_absolute() else root / candidate).resolve()
    try:
        relative = target.relative_to(root)
    except ValueError as exc:
        raise ValueError("Path outside allowed project root") from exc
    if allowed_subdir is not None:
        allowed = (root / allowed_subdir).resolve()
        if target != allowed and allowed not in target.parents:
            raise ValueError("Path outside allowed raw subtree")
    if not relative.parts or any(v in (".", "..") for v in relative.parts):
        raise ValueError("Invalid relative path")
    return relative.as_posix()


def canonical_raw_ref(file_path, locator, source_id=None, project_root=None):
    """Canonical JSON raw_ref for ROR ZIP JSON indices or HTML table/row.

    Accepted locators: ``archive.json#/0`` (also nested ZIP members) and
    ``table1/row1`` (positive, 1-based HTML table and row indexes).
    Pass an explicit project_root for every shared-consumer call.
    """
    is_zip_json = (isinstance(locator, str) and
                   re.fullmatch(r"[A-Za-z0-9_.\-/]+\.json#/(?:0|[1-9][0-9]*)", locator) and
                   all(part not in ("", ".", "..") for part in locator.split("#/")[0].split("/")))
    is_html = (isinstance(locator, str) and
               re.fullmatch(r"table[1-9][0-9]*/row[1-9][0-9]*", locator))
    if not (is_zip_json or is_html):
        raise ValueError("Invalid raw_ref locator: expected file.json#/index or tableN/rowN")
    ref = {"file": canonical_project_path(file_path, project_root), "locator": locator}
    if source_id is not None:
        ref["source_id"] = str(source_id)
    return json.dumps(ref, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _utc_timestamp(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
        return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError) as exc:
        raise ValueError("retrieved_at_utc must be an offset-aware UTC timestamp") from exc


def _validated_manifest_row(row, project_root, *, existing):
    """Validate the entire six-column row; never repair existing evidence."""
    if not isinstance(row, dict) or set(row) != set(MANIFEST_COLUMNS):
        raise ValueError("Malformed MANIFEST row or missing six-column schema")
    if any(value is None for value in row.values()):
        raise ValueError("Malformed MANIFEST row: required fields are absent")
    normalized = {column: str(row[column]) for column in MANIFEST_COLUMNS}
    file_name = canonical_project_path(normalized["file"], project_root, "data/raw")
    if existing and normalized["file"] != file_name:
        raise ValueError("Existing MANIFEST path is not canonical project-relative POSIX")
    if file_name.endswith("/.gitkeep") or file_name == "data/raw/.gitkeep":
        raise ValueError("Do not register .gitkeep as a raw snapshot")
    normalized["file"] = file_name
    url = normalized["source_url"]
    parsed_url = urlsplit(url)
    if url != url.strip() or parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
        raise ValueError("Invalid MANIFEST source_url")
    timestamp = normalized["retrieved_at_utc"]
    if existing and not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|\+00:00)",
        timestamp,
    ):
        raise ValueError("Existing MANIFEST retrieved_at_utc must be an explicit UTC timestamp")
    canonical_timestamp = _utc_timestamp(timestamp)
    digest = normalized["sha256"]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        raise ValueError("Invalid MANIFEST sha256")
    normalized["sha256"] = digest.lower()
    # rows is nullable in the shared data contract; non-null is an integer >= 0.
    if normalized["rows"] and not re.fullmatch(r"(?:0|[1-9][0-9]*)", normalized["rows"]):
        raise ValueError("MANIFEST rows must be blank or a nonnegative integer")
    # Do not rewrite original acquisition metadata on same-path reuse.
    if not existing:
        normalized["retrieved_at_utc"] = canonical_timestamp
    return normalized


def register_manifest_record(manifest_path, record, project_root):
    """Single-writer registration; validate *all* existing evidence before reuse.

    Updates use a same-directory temporary file + os.replace. No concurrency
    guarantee: Member 6 must coordinate sequential registration by the team.
    """
    path = Path(manifest_path)
    if path.is_symlink() or not path.parent.is_dir():
        raise ValueError("Manifest must have an existing, non-symlink parent")
    root = Path(project_root).resolve()
    entry = _validated_manifest_row(record, root, existing=False)
    existing = []
    if path.is_file():
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(MANIFEST_COLUMNS):
                raise ValueError("Existing MANIFEST header is invalid")
            existing = list(reader)
    seen = set()
    previous = None
    for row in existing:
        checked = _validated_manifest_row(row, root, existing=True)
        file_name = checked["file"]
        if file_name in seen:
            raise ValueError("Duplicate MANIFEST path")
        seen.add(file_name)
        raw = root / file_name
        if raw.is_symlink() or not raw.is_file() or sha256_file(raw) != checked["sha256"]:
            raise ValueError("Existing MANIFEST raw file/hash integrity mismatch")
        if file_name == entry["file"]:
            previous = checked
    # Any malformed unrelated entry has already failed, before any reuse/append.
    if previous is not None:
        if previous["sha256"] != entry["sha256"]:
            raise ValueError("Conflicting hash for registered raw snapshot")
        return False
    raw = root / entry["file"]
    if raw.is_symlink() or not raw.is_file() or sha256_file(raw) != entry["sha256"]:
        raise ValueError("Raw file missing or does not match manifest hash")
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=MANIFEST_COLUMNS)
            writer.writeheader()
            writer.writerows(existing + [entry])
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return True


def save_raw_snapshot_bytes(payload, destination, expected_sha256=None):
    """Immutable bytes acquisition helper for HTTP HTML or other raw sources.

    A missing published SHA256 is supported (e.g. Wikipedia HTML). Returns
    the bytes hash and actual acquisition timestamp; callers register it.
    """
    data = bytes(payload)
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256.lower().strip():
        raise ValueError("Provided bytes do not match expected SHA256")
    path = Path(destination)
    if not path.parent.is_dir():
        raise FileNotFoundError(path.parent)
    if path.is_symlink():
        raise ValueError("Refusing to reuse a symlink as a raw snapshot")
    if path.exists():
        if path.is_file() and sha256_file(path) == digest:
            return {"path": path, "sha256": digest, "created": False, "retrieved_at_utc": None}
        raise ValueError("Raw destination exists with conflicting bytes")
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".part", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _exclusive_publish(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return {"path": path, "sha256": digest, "created": True,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _exclusive_publish(temp_path, destination):
    try:
        os.link(temp_path, destination)
    except OSError as exc:
        raise OSError(exc.errno, "Immutable snapshot publication requires hard links "
                      "on the same filesystem; destination was not overwritten", str(destination)) from exc


def sha256_file(path):
    """Calculate SHA256 without changing the file."""
    digest = hashlib.sha256()

    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def verify_sha256(path, expected_hash):
    """Check whether a file matches its expected SHA256."""
    actual_hash = sha256_file(path)
    return actual_hash == expected_hash.strip().lower()


def build_manifest_record(file_path, source_url, retrieved_at_utc, rows, notes="", project_root=None):
    """Prepare one manifest record without writing a CSV file."""
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(path)

    if rows < 0:
        raise ValueError("Row count cannot be negative")

    root = project_root or (Path.cwd() if path.resolve().is_relative_to(Path.cwd().resolve()) else path.parent)
    return {
        "file": canonical_project_path(path, root),
        "source_url": source_url,
        "retrieved_at_utc": _utc_timestamp(retrieved_at_utc),
        "sha256": sha256_file(path),
        "rows": rows,
        "notes": notes,
    }


def iter_egyptian_ror_records(zip_path):
    """Yield original Egyptian ROR records with JSON array positions."""
    import json
    import zipfile

    with zipfile.ZipFile(zip_path) as archive:
        json_files = [
            name for name in archive.namelist()
            if name.endswith(".json")
        ]

        if len(json_files) != 1:
            raise ValueError("Expected exactly one ROR JSON file")

        with archive.open(json_files[0]) as source:
            records = json.load(source)

    if not isinstance(records, list):
        raise ValueError("ROR JSON root must be a list")

    for index, record in enumerate(records):
        locations = record.get("locations") or []

        is_egyptian = any(
            location.get("geonames_details", {}).get("country_code") == "EG"
            for location in locations
        )

        if is_egyptian:
            yield index, record


def ror_record_to_row(record, index, zip_path, json_filename, project_root=None):
    """Convert an Egyptian ROR record to a proposed interim row."""
    import json

    def json_cell(value):
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":")
        )

    names = record.get("names") or []

    def select_name(language):
        candidates = [
            (i, name)
            for i, name in enumerate(names)
            if name.get("lang") == language
            and name.get("value")
            and (
                "label" in name.get("types", [])
                or "ror_display" in name.get("types", [])
            )
        ]

        if not candidates:
            return None, None

        for i, name in candidates:
            if "ror_display" in name.get("types", []):
                return i, name["value"]

        i, name = candidates[0]
        return i, name["value"]

    ar_index, name_ar = select_name("ar")
    en_index, name_en = select_name("en")

    selected = {ar_index, en_index}

    extra_names = [
        {
            "value": name.get("value"),
            "lang": name.get("lang"),
            "types": name.get("types", []),
        }
        for i, name in enumerate(names)
        if i not in selected
        and "acronym" not in name.get("types", [])
    ]

    acronyms = [
        {
            "value": name.get("value"),
            "lang": name.get("lang"),
            "types": name.get("types", []),
        }
        for name in names
        if "acronym" in name.get("types", [])
    ]

    locations = record.get("locations") or []

    if not any(
        loc.get("geonames_details", {}).get("country_code") == "EG"
        for loc in locations
    ):
        raise ValueError("Record has no Egyptian location")

    ror_id = record.get("id")

    if not ror_id:
        raise ValueError("ROR ID is missing")

    zip_path = Path(zip_path)
    root = project_root or (Path.cwd() if zip_path.resolve().is_relative_to(Path.cwd().resolve()) else zip_path.parent)
    raw_ref = json.loads(canonical_raw_ref(
        zip_path, f"{json_filename}#/{index}", ror_id, root))

    return {
        "ror_id": ror_id,
        "name_ar": name_ar,
        "name_en": name_en,
        "aliases": json_cell(extra_names),
        "acronyms": json_cell(acronyms),
        "former_names": None,
        "country_code": "EG",
        "organization_type": json_cell(record.get("types") or []),
        "relationships": json_cell(record.get("relationships") or []),
        "raw_ref": json_cell(raw_ref),
    }


def download_snapshot(source_url, destination, expected_sha256, timeout=None, config=None):
    """Download a verified raw snapshot without overwriting files."""
    import os
    import tempfile
    import requests

    path = Path(destination)
    if timeout is None:
        seconds = ((config or {}).get("api") or {}).get("timeout_seconds")
        timeout = (10, int(seconds)) if seconds is not None else (10, 120)
    if any(not isinstance(value, (int, float)) or value <= 0 for value in timeout):
        raise ValueError("Timeouts must be positive")

    if not isinstance(expected_sha256, str):
        raise ValueError("Expected SHA256 must be a string")

    expected = expected_sha256.strip().lower()

    if (
        len(expected) != 64
        or any(char not in "0123456789abcdef" for char in expected)
    ):
        raise ValueError("Expected SHA256 must be 64 hex characters")

    # Never download again if the saved snapshot is valid.
    if path.exists():
        if path.is_file() and verify_sha256(path, expected):
            return path

        raise ValueError(
            "Destination already exists but is not a valid snapshot"
        )

    if not path.parent.is_dir():
        raise FileNotFoundError(
            f"Snapshot directory does not exist: {path.parent}"
        )

    temp_path = None

    try:
        with requests.get(
            source_url,
            stream=True,
            timeout=timeout,
        ) as response:
            response.raise_for_status()

            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{path.name}.",
                suffix=".part",
                dir=path.parent,
                delete=False,
            ) as temporary:
                temp_path = Path(temporary.name)

                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if chunk:
                        temporary.write(chunk)

        # Validate the downloaded bytes before publishing.
        if not verify_sha256(temp_path, expected):
            raise ValueError("Downloaded snapshot SHA256 mismatch")

        # Exclusive hard link: fails if destination already exists.
        # Temporary file is on the same filesystem.
        _exclusive_publish(temp_path, path)

        return path

    finally:
        # Remove only the temporary file created by this call.
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def export_egyptian_ror_csv(
    zip_path, destination, expected_sha256=None
):
    """Export Egyptian ROR records without replacing existing files."""
    import csv
    import os
    import tempfile
    import zipfile

    source = Path(zip_path)
    target = Path(destination)

    columns = [
        "ror_id", "name_ar", "name_en", "aliases",
        "acronyms", "former_names", "country_code",
        "organization_type", "relationships", "raw_ref",
    ]

    if not source.is_file():
        raise FileNotFoundError(source)

    if target.exists() or target.is_symlink():
        raise FileExistsError(
            f"Destination already exists: {target}"
        )

    if not target.parent.is_dir():
        raise FileNotFoundError(target.parent)

    if expected_sha256 is not None:
        if not verify_sha256(source, expected_sha256):
            raise ValueError("Source ZIP SHA256 mismatch")

    with zipfile.ZipFile(source) as archive:
        json_files = [
            name for name in archive.namelist()
            if name.endswith(".json")
        ]

    if len(json_files) != 1:
        raise ValueError("Expected exactly one ROR JSON file")

    json_filename = json_files[0]
    temp_path = None
    count = 0
    seen_ids = set()

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            prefix=f".{target.name}.",
            suffix=".part",
            dir=target.parent,
            delete=False,
        ) as temporary:
            temp_path = Path(temporary.name)

            writer = csv.DictWriter(
                temporary,
                fieldnames=columns,
                extrasaction="raise",
            )

            writer.writeheader()

            for index, record in iter_egyptian_ror_records(source):
                row = ror_record_to_row(
                    record,
                    index,
                    source,
                    json_filename,
                )

                ror_id = row["ror_id"]

                if ror_id in seen_ids:
                    raise ValueError(
                        f"Duplicate ROR ID: {ror_id}"
                    )

                seen_ids.add(ror_id)
                writer.writerow(row)
                count += 1

        if count == 0:
            raise ValueError("No Egyptian ROR records found")

        # Publish the complete file only if destination is absent.
        # Hard linking prevents accidental overwrite.
        _exclusive_publish(temp_path, target)

        return count

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
