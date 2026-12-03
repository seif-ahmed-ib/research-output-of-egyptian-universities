import pandas as pd
import pytest

from src.profiling import plot_missingness


def test_missingness_chart_is_created(tmp_path):
    df = pd.DataFrame({
        "ror_id": ["A", "B", "C"],
        "name_ar": ["Example", None, None],
        "name_en": ["A", "B", "C"],
    })

    output = tmp_path / "missingness.png"

    result = plot_missingness(df, output)

    assert result == output
    assert output.is_file()
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_existing_figure_is_preserved(tmp_path):
    df = pd.DataFrame({"ror_id": ["A", "B"]})
    output = tmp_path / "missingness.png"

    output.write_bytes(b"DO NOT OVERWRITE")

    with pytest.raises(FileExistsError):
        plot_missingness(df, output)

    assert output.read_bytes() == b"DO NOT OVERWRITE"


def test_duplicate_columns_are_rejected(tmp_path):
    df = pd.DataFrame([[1, 2]], columns=["id", "id"])
    output = tmp_path / "missingness.png"

    with pytest.raises(ValueError, match="Duplicate"):
        plot_missingness(df, output)

    assert not output.exists()
