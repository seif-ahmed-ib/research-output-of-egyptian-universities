import json

import pytest

from src.files import ror_record_to_row


EG = {"geonames_details": {"country_code": "EG"}}
GR = {"geonames_details": {"country_code": "GR"}}


def sample_record():
    return {
        "id": "https://ror.org/example",
        "locations": [EG],
        "names": [
            {
                "value": "Alternative University Name",
                "lang": "en",
                "types": ["label"],
            },
            {
                "value": "Demo University",
                "lang": "en",
                "types": ["label", "ror_display"],
            },
            {
                "value": "\u062c\u0627\u0645\u0639\u0629",
                "lang": "ar",
                "types": ["label"],
            },
            {
                "value": "Demo Uni",
                "lang": "en",
                "types": ["alias"],
            },
            {
                "value": "DU",
                "lang": "en",
                "types": ["acronym"],
            },
        ],
        "types": ["education"],
        "relationships": [
            {
                "type": "related",
                "id": "https://ror.org/related",
                "label": "Related Organization",
            }
        ],
    }


def test_conversion_preserves_names():
    row = ror_record_to_row(
        sample_record(), 7, "data/raw/ror/sample.zip", "ror.json"
    )

    assert len(row) == 10
    assert row["name_en"] == "Demo University"
    assert row["name_ar"] == "\u062c\u0627\u0645\u0639\u0629"

    aliases = json.loads(row["aliases"])
    acronyms = json.loads(row["acronyms"])

    assert any(
        item["value"] == "Alternative University Name"
        and "label" in item["types"]
        for item in aliases
    )
    assert any(item["value"] == "Demo Uni" for item in aliases)
    assert any(item["value"] == "DU" for item in acronyms)


def test_conversion_preserves_relationships_and_reference():
    row = ror_record_to_row(
        sample_record(), 7, "data/raw/ror/sample.zip", "ror.json"
    )

    relationships = json.loads(row["relationships"])
    raw_ref = json.loads(row["raw_ref"])

    assert relationships[0]["type"] == "related"
    assert relationships[0]["id"] == "https://ror.org/related"
    assert json.loads(row["organization_type"]) == ["education"]
    assert raw_ref["locator"] == "ror.json#/7"
    assert raw_ref["source_id"] == "https://ror.org/example"


def test_missing_arabic_name_is_not_invented():
    record = sample_record()
    record["names"] = [
        name for name in record["names"]
        if name["lang"] != "ar"
    ]

    row = ror_record_to_row(
        record, 0, "data/raw/ror/sample.zip", "ror.json"
    )

    assert row["name_ar"] is None
    assert row["former_names"] is None


def test_non_egyptian_record_rejected():
    record = sample_record()
    record["locations"] = [GR]

    with pytest.raises(ValueError, match="Egyptian"):
        ror_record_to_row(record, 0, "sample.zip", "ror.json")


def test_missing_ror_id_rejected():
    record = sample_record()
    record.pop("id")

    with pytest.raises(ValueError, match="ROR ID"):
        ror_record_to_row(record, 0, "sample.zip", "ror.json")
