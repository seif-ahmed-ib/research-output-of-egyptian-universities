import pandas as pd
import pytest

from src.profiling import profile_dataset_structure


def test_profiles_types_duplicates_and_ranges():
    df = pd.DataFrame({
        "ror_id": ["A", "A", "B"],
        "score": [10, 10, 20],
        "date": pd.to_datetime([
            "2024-01-01",
            "2024-01-01",
            "2024-04-01",
        ]),
    })

    result = profile_dataset_structure(df, "ror_id")
    summary = result["summary"]
    columns = result["columns"].set_index("column")

    assert summary["row_count"] == 3
    assert summary["column_count"] == 3
    assert summary["duplicate_rows"] == 1
    assert summary["duplicate_key_count"] == 1
    assert summary["missing_key_count"] == 0

    assert columns.loc["score", "numeric_min"] == 10
    assert columns.loc["score", "numeric_max"] == 20
    assert columns.loc["date", "datetime_min"].startswith(
        "2024-01-01"
    )


def test_missing_keys_are_counted():
    df = pd.DataFrame({
        "ror_id": ["A", None, "A"],
    })

    result = profile_dataset_structure(df, "ror_id")

    assert result["summary"]["missing_key_count"] == 1
    assert result["summary"]["duplicate_key_count"] == 1


def test_empty_dataframe():
    df = pd.DataFrame({
        "ror_id": pd.Series(dtype="string"),
        "value": pd.Series(dtype="float64"),
    })

    result = profile_dataset_structure(df, "ror_id")

    assert result["summary"]["row_count"] == 0
    assert result["summary"]["duplicate_rows"] == 0
    assert result["summary"]["duplicate_key_count"] == 0


def test_unknown_key_is_rejected():
    df = pd.DataFrame({"name": ["Example"]})

    with pytest.raises(KeyError):
        profile_dataset_structure(df, "ror_id")


def test_text_values_are_not_guessed_as_numeric():
    df = pd.DataFrame({
        "ror_id": ["A", "B"],
        "text_number": ["10", "20"],
    })

    result = profile_dataset_structure(df, "ror_id")
    columns = result["columns"].set_index("column")

    assert pd.isna(
        columns.loc["text_number", "numeric_min"]
    )


def test_duplicate_column_names_are_rejected():
    df = pd.DataFrame([[1, 2]], columns=["id", "id"])

    with pytest.raises(ValueError, match="Duplicate"):
        profile_dataset_structure(df)
