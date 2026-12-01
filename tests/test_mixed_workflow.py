from pathlib import Path

import pytest

from src.mixed_workflow import run


def test_mixed_workflow_refuses_missing_real_wikipedia_input(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Run `python -m src.scraping fetch` first"):
        run(tmp_path / "missing_real_wikipedia.csv")
