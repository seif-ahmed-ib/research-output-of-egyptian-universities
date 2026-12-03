"""Week 02 / File ingestion: validate the downloaded ROR snapshot offline.

Run from repository root:
    python -m scripts.member1.snapshot_check

Nothing is downloaded or modified.
"""

from pathlib import Path
from zipfile import ZipFile
import argparse

from src.files import sha256_file

DEFAULT_ZIP = Path("data/raw/ror/v2.16-2026-11-19-ror-data.zip")
EXPECTED_SHA256 = (
    "40bdfe53bcf8c5216ce9f1af35ab07"
    "b4851aa6083738654ac6c570834f98136b"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--sha256", default=EXPECTED_SHA256)
    args = parser.parse_args()

    if not args.zip.is_file():
        parser.error(f"ROR archive is missing: {args.zip}")

    actual_hash = sha256_file(args.zip)
    print("=== ROR RAW SNAPSHOT ===")
    print("File:", args.zip)
    print("SHA256:", actual_hash)
    if actual_hash != args.sha256.strip().lower():
        raise ValueError("SHA256 mismatch; source was not modified")

    with ZipFile(args.zip) as archive:
        members = archive.namelist()
        json_members = [name for name in members if name.endswith(".json")]
        if len(json_members) != 1:
            raise ValueError("Expected exactly one ROR JSON member")
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC check failed")

    print("ZIP members:", members)
    print("Snapshot integrity: PASSED")
    print("No files modified")


if __name__ == "__main__":
    main()
