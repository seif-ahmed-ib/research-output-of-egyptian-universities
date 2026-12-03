import json
import zipfile

import pytest

from src.files import iter_egyptian_ror_records


def test_extract_egyptian_organizations(tmp_path):
    records = [
        {
            "id": "https://ror.org/example1",
            "locations": [
                {"geonames_details": {"country_code": "GR"}}
            ],
        },
        {
            "id": "https://ror.org/example2",
            "locations": [
                {"geonames_details": {"country_code": "EG"}}
            ],
            "names": [{"value": "Test University"}],
            "relationships": [],
        },
        {
            "id": "https://ror.org/example3",
            "locations": [],
        },
        {
            "id": "https://ror.org/example4",
            "locations": [
                {"geonames_details": {"country_code": "GR"}},
                {"geonames_details": {"country_code": "EG"}},
            ],
        },
    ]

    zip_path = tmp_path / "sample.zip"

    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("sample.json", json.dumps(records))

    result = list(iter_egyptian_ror_records(zip_path))

    assert len(result) == 2
    assert [index for index, _ in result] == [1, 3]
    assert result[0][1]["id"] == "https://ror.org/example2"
    assert result[0][1]["names"] == [
        {"value": "Test University"}
    ]


def test_reject_invalid_json_root(tmp_path):
    zip_path = tmp_path / "invalid.zip"

    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("sample.json", json.dumps({"id": "test"}))

    with pytest.raises(ValueError, match="root must be a list"):
        list(iter_egyptian_ror_records(zip_path))
