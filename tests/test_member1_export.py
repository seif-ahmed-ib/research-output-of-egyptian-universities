import hashlib
import json
from zipfile import ZipFile

import pandas as pd
import pytest

from src.files import export_egyptian_ror_csv


def make_record(ror_id, country):
    return {
        "id": ror_id,
        "names": [
            {
                "value": "Example University",
                "lang": "en",
                "types": ["ror_display", "label"],
            }
        ],
        "locations": [
            {
                "geonames_details": {
                    "country_code": country
                }
            }
        ],
        "types": ["education"],
        "relationships": [],
    }


def make_zip(path, records):
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "ror-data.json",
            json.dumps(records),
        )


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_export_egyptian_records(tmp_path):
    source = tmp_path / "source.zip"
    output = tmp_path / "egypt.csv"

    make_zip(
        source,
        [
            make_record("https://ror.org/eg1", "EG"),
            make_record("https://ror.org/us1", "US"),
        ],
    )

    count = export_egyptian_ror_csv(
        source, output, sha256(source)
    )

    df = pd.read_csv(output, dtype="string")

    assert count == 1
    assert len(df) == 1
    assert df.loc[0, "ror_id"] == "https://ror.org/eg1"
    assert df.loc[0, "country_code"] == "EG"
    assert df.loc[0, "name_en"] == "Example University"

    raw_ref = json.loads(df.loc[0, "raw_ref"])

    assert raw_ref["source_id"] == "https://ror.org/eg1"
    assert raw_ref["locator"] == "ror-data.json#/0"


def test_export_never_overwrites(tmp_path):
    source = tmp_path / "source.zip"
    output = tmp_path / "egypt.csv"

    make_zip(
        source,
        [make_record("https://ror.org/eg1", "EG")],
    )

    output.write_bytes(b"EXISTING DATA")

    with pytest.raises(FileExistsError):
        export_egyptian_ror_csv(source, output)

    assert output.read_bytes() == b"EXISTING DATA"


def test_export_rejects_wrong_hash(tmp_path):
    source = tmp_path / "source.zip"
    output = tmp_path / "egypt.csv"

    make_zip(
        source,
        [make_record("https://ror.org/eg1", "EG")],
    )

    with pytest.raises(ValueError, match="SHA256 mismatch"):
        export_egyptian_ror_csv(
            source,
            output,
            "0" * 64,
        )

    assert not output.exists()


def test_export_rejects_invalid_root(tmp_path):
    source = tmp_path / "source.zip"
    output = tmp_path / "egypt.csv"

    make_zip(source, {"not": "a list"})

    with pytest.raises(ValueError, match="root"):
        export_egyptian_ror_csv(source, output)

    assert not output.exists()
    assert not list(tmp_path.glob("*.part"))


def test_export_rejects_duplicate_ids(tmp_path):
    source = tmp_path / "source.zip"
    output = tmp_path / "egypt.csv"

    record = make_record("https://ror.org/eg1", "EG")
    make_zip(source, [record, record])

    with pytest.raises(ValueError, match="Duplicate ROR ID"):
        export_egyptian_ror_csv(source, output)

    assert not output.exists()
    assert not list(tmp_path.glob("*.part"))
