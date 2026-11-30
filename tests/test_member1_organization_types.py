import pandas as pd
import pytest

from src.profiling import (
    profile_organization_types,
    plot_organization_types,
)


def test_counts_multiple_types_without_double_counting():
    df = pd.DataFrame({
        "organization_type": [
            '["education","funder"]',
            '["education"]',
            '["funder","funder"]',
        ],
    })

    result = profile_organization_types(df)

    assert result["education"] == 2
    assert result["funder"] == 2


def test_invalid_json_is_rejected():
    df = pd.DataFrame({
        "organization_type": ["not json"],
    })

    with pytest.raises(ValueError, match="Invalid"):
        profile_organization_types(df)


def test_chart_is_created(tmp_path):
    df = pd.DataFrame({
        "organization_type": [
            '["education"]',
            '["healthcare"]',
        ],
    })

    output = tmp_path / "types.png"

    result = plot_organization_types(df, output)

    assert result.is_file()
    assert result.read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )


def test_existing_chart_is_preserved(tmp_path):
    df = pd.DataFrame({
        "organization_type": ['["education"]'],
    })

    output = tmp_path / "types.png"
    output.write_bytes(b"EXISTING")

    with pytest.raises(FileExistsError):
        plot_organization_types(df, output)

    assert output.read_bytes() == b"EXISTING"
