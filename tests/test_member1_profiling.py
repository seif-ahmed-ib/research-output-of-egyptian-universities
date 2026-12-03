import pandas as pd
import pytest

from src.profiling import (
    profile_columns,
    profile_json_arrays,
)


def test_column_profiling():
    df = pd.DataFrame({
        "name": ["Cairo", None, "Cairo"],
        "year": [2020, None, 2022],
    })

    result = profile_columns(df).set_index("column")

    assert result.loc["name", "missing_count"] == 1
    assert result.loc["name", "unique_non_null"] == 1
    assert result.loc["name", "missing_pct"] == 33.33
    assert result.loc["year", "unique_non_null"] == 2


def test_empty_dataframe():
    df = pd.DataFrame({
        "id": pd.Series(dtype="string")
    })

    result = profile_columns(df)

    assert result.loc[0, "total_rows"] == 0
    assert result.loc[0, "missing_pct"] == 0


def test_duplicate_column_names():
    df = pd.DataFrame(
        [[1, 2]],
        columns=["id", "id"]
    )

    with pytest.raises(ValueError, match="Duplicate"):
        profile_columns(df)


def test_json_array_profiling():
    df = pd.DataFrame({
        "values": [
            "[]",
            '["A"]',
            None,
            "invalid json",
            '{"key": 1}',
        ]
    })

    result = profile_json_arrays(df, ["values"])
    row = result.iloc[0]

    assert row["missing"] == 1
    assert row["empty_array"] == 1
    assert row["nonempty_array"] == 1
    assert row["invalid_json_array"] == 2


def test_missing_json_column():
    df = pd.DataFrame({"id": [1]})

    with pytest.raises(KeyError):
        profile_json_arrays(df, ["aliases"])


def test_multiple_json_columns():
    df = pd.DataFrame({
        "aliases": ["[]", '["A"]'],
        "relationships": ["[]", "[]"],
    })

    result = profile_json_arrays(
        df, ["aliases", "relationships"]
    ).set_index("column")

    assert result.loc["aliases", "nonempty_array"] == 1
    assert result.loc["relationships", "empty_array"] == 2
