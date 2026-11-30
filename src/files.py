"""File utilities for Project 23 Phase 1."""

from pathlib import Path
import hashlib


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


def build_manifest_record(file_path, source_url, retrieved_at_utc, rows, notes=""):
    """Prepare one manifest record without writing a CSV file."""
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(path)

    if rows < 0:
        raise ValueError("Row count cannot be negative")

    return {
        "file": path.as_posix(),
        "source_url": source_url,
        "retrieved_at_utc": retrieved_at_utc,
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


def ror_record_to_row(record, index, zip_path, json_filename):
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

    raw_ref = {
        "file": Path(zip_path).as_posix(),
        "locator": f"{json_filename}#/{index}",
        "source_id": ror_id,
    }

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


def download_snapshot(source_url, destination, expected_sha256):
    """Download a verified raw snapshot without overwriting files."""
    import os
    import tempfile
    import requests

    path = Path(destination)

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
            timeout=(10, 120),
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
        os.link(temp_path, path)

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
        os.link(temp_path, target)

        return count

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
